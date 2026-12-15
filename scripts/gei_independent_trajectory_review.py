#!/usr/bin/env python3
"""Read-only, separately implemented replay of archived EXP11b test dispatch.
No controller/solver imports, no raw trajectory publication, no human signoff.
"""
import argparse, hashlib, json, math
from collections import deque
from pathlib import Path
import numpy as np
import pandas as pd

p=argparse.ArgumentParser()
p.add_argument("--frozen",type=Path,required=True)
p.add_argument("--revision",type=Path,required=True)
p.add_argument("--out",type=Path,required=True)
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
DT=.25; EPS=1e-5; TOL=1e-4
def readjson(p):return json.loads(p.read_text())
def verify(root,manifest,name):
    r=next(r for r in manifest["files"] if r["path"]==name)
    f=root/name
    with f.open("rb") as stream: h=hashlib.file_digest(stream,"sha256").hexdigest()
    assert h==r["sha256"] and f.stat().st_size==r["bytes"],name
    return f
fm=readjson(a.frozen/"manifest.json")
rm=readjson(a.revision/"manifest.json")
assert fm["source_commit"]=="9efc097165f3909cae6055bc184035b26b9d73ed"
assert rm["frozen_archive_commit"]=="8a7526f548bb09a0136576e3dca831c9fef17e82"
summary=readjson(verify(a.revision,rm,"summary.json"))
raw=pd.read_csv(verify(a.frozen,fm,"exp02c/thermal_timeseries.csv.gz"))
raw=raw.loc[raw.thermal_scenario=="reference"].copy()
raw["utc_start"]=pd.to_datetime(raw["utc_start"],utc=True)
cases={}
for case,d in raw.groupby("case"):
    d=d.sort_values("utc_start").reset_index(drop=True)
    assert len(d)==35040 and (np.diff(d.utc_start.array.asi8)==900*10**9).all()
    cases[case]=d
assert len(cases)==4
cap=math.ceil(1.1*max(d.it_kw_assumed.iloc[:219*96].max() for d in cases.values())/10)*10
assert cap==summary["it_capacity_kw"]==440
keycols=["case","grid_limit_kw","flex_fraction","deadline_hours","policy"]
def key(r):return tuple(r[k] for k in keycols)
expected={key(r):r for r in summary["test_results"]}
assert len(expected)==120
reports=[];errors=[]
def close(x,y,tol=TOL):
    return abs(float(x)-float(y))<=tol
def maxabs(x):return float(np.max(np.abs(x)))
def replay(d,case,limit,frac,hours,policy):
    d=d.copy();d["utc_start"]=pd.to_datetime(d["utc_start"],utc=True)
    d=d.sort_values("utc_start")
    s=cases[case].iloc[292*96:].reset_index(drop=True)
    assert len(d)==len(s)==7008
    assert np.array_equal(d.utc_start.array.asi8,s.utc_start.array.asi8)
    v=lambda n:d[n].to_numpy(float)
    assert np.isfinite(d.select_dtypes("number").to_numpy()).all()
    it,power=v("original_it_kw"),v("scheduled_it_kw")
    x=v("executed_kwh"); arr=it*frac*DT
    g,c,dis,k,u,pv=[v(z) for z in ("grid_import_kw","charge_kw","discharge_kw","curtailment_kw","unserved_kw","pv_available_kw")]
    E0,E1=v("soc_start_kwh"),v("soc_end_kwh")
    t0,t1,q,load=[v(z) for z in ("room_start_c","room_end_c","cooling_kw_th","facility_kw")]
    ambient,cop,price=[v(z) for z in ("ambient_c","cop","price_eur_mwh")]
    # Reconstruct the specified deterministic PV proxy from UTC timestamps.
    clock=s.utc_start+pd.Timedelta(hours=1)
    season=np.cos((clock.dt.dayofyear.to_numpy()-172)*2*np.pi/365.25)
    light=12+4*season
    hour=clock.dt.hour.to_numpy()+clock.dt.minute.to_numpy()/60+DT/2
    phase=(hour-12)/light+.5
    pv_ref=500*(.65+.15*season)*np.where((phase>0)&(phase<1),np.sin(np.pi*phase),0)
    # Independent FIFO lot accounting, with explicit release and deadline.
    queue=deque();back=np.zeros(len(d));late=np.zeros(len(d));unreleased=0.
    deadline=round(hours/DT)
    for i,(a0,e) in enumerate(zip(arr,x)):
        if a0>0:queue.append([min(i+deadline,len(d)-1),float(a0)])
        left=float(e)
        while left>1e-10 and queue:
            lot=queue[0];take=min(lot[1],left);left-=take;lot[1]-=take
            if lot[1]<=1e-10:queue.popleft()
        unreleased=max(unreleased,left)
        back[i]=sum(lot[1] for lot in queue)
        late[i]=sum(lot[1] for lot in queue if lot[0]<=i)
    alpha=math.exp(-DT/20);beta=1-alpha
    eq=ambient+(power-q)/2
    qref=np.clip(power+2*(ambient+(alpha*t0-24)/beta),0,600)
    overload=np.maximum(it*(1-frac)-cap,0)
    import_cost=g*price*DT/1000
    wear=20*dis*DT/.95/1000
    terminal=np.minimum(np.minimum(250,np.maximum(load[-96:]-pv[-96:],0)),np.maximum(E0[-96:]-100,0)*.95/DT)
    residual={
        "input_it_kw":maxabs(it-s.it_kw_assumed.to_numpy()),
        "input_price_eur_mwh":maxabs(price-s.price_eur_mwh.to_numpy()),
        "input_ambient_c":maxabs(ambient-s.ambient_synthetic_c.to_numpy()),
        "input_cop":maxabs(cop-s.cop_assumed.to_numpy()),
        "input_pv_kw":maxabs(pv-pv_ref),
        "initial_temp_c":abs(t0[0]-s.room_start_c.iloc[0]),
        "initial_soc_kwh":abs(E0[0]-100),
        "bus_kw":maxabs(pv+g+dis+u-load-c-k),
        "soc_kwh":maxabs(E1-E0-DT*(.95*c-dis/.95)),
        "soc_continuity_kwh":maxabs(E0[1:]-E1[:-1]),
        "thermal_c":maxabs(t1-(alpha*t0+beta*eq)),
        "thermal_continuity_c":maxabs(t0[1:]-t1[:-1]),
        "thermostat_kw":maxabs(q-qref),
        "facility_kw":maxabs(load-1.05*power-q/cop),
        "arrival_kwh":maxabs(arr-v("arrival_kwh")),
        "fifo_backlog_kwh":maxabs(back-v("backlog_kwh")),
        "fifo_overdue_kwh":maxabs(late-v("overdue_kwh")),
        "execution_before_release_kwh":float(unreleased),
        "scheduled_it_kw":maxabs(power-it*(1-frac)-x/DT),
        "overload_kw":maxabs(overload-v("mandatory_overload_kw")),
        "battery_loss_kwh":maxabs(DT*(.05*c+(1/.95-1)*dis)-v("battery_loss_kwh")),
        "import_cost_eur":maxabs(import_cost-v("import_cost_eur")),
        "wear_cost_eur":maxabs(wear-v("wear_cost_eur")),
        "terminal_charge_kw":maxabs(c[-96:]),
        "terminal_dispatch_kw":maxabs(dis[-96:]-terminal)}
    checks={
        "nonnegative":min(g.min(),c.min(),dis.min(),k.min(),u.min(),x.min(),q.min(),pv.min(),power.min())>=-EPS,
        "grid_bound":g.max()<=limit+EPS,
        "battery_power_bound":max(c.max(),dis.max())<=250+EPS,
        "soc_bound":min(E0.min(),E1.min())>=100-EPS and max(E0.max(),E1.max())<=900+EPS,
        "cooling_bound":q.max()<=600+EPS,
        "no_opposing_battery":not np.any((c>EPS)&(dis>EPS)),
        "no_import_curtailment":not np.any((g>EPS)&(k>EPS)),
        "discharge_deficit_only":bool(np.all(dis<=np.maximum(load-pv,0)+EPS)),
        "curtail_surplus_only":bool(np.all(k<=np.maximum(pv-load,0)+EPS)),
        "capacity_or_explicit_overload":bool(np.all(power<=cap+overload+EPS)),
        "unserved_not_above_demand":bool(np.all(u<=load+EPS))}
    feasible=bool(u.max()<=EPS and late.max()<=EPS and back[-1]<=EPS and abs(E1[-1]-100)<=EPS and max(t0.max(),t1.max())<=27+EPS and overload.max()<=EPS)
    ramp=np.abs(np.diff(g))/DT
    total=float(np.sum(import_cost+wear))
    metrics={"feasible":feasible,"objective_eur":total if feasible else None,
             "raw_import_plus_wear_eur":total,"unserved_mwh":float(u.sum()*DT/1000),
             "unserved_intervals":int((u>EPS).sum()),"max_unserved_kw":float(u.max()),
             "p95_abs_ramp_kw_h":float(np.quantile(ramp,.95)),"peak_grid_kw":float(g.max()),
             "equivalent_full_cycles":float(dis.sum()*DT/.95/1000),
             "shifted_it_mwh":float(np.abs(power-it).sum()*DT/2000),
             "curtailed_pv_mwh":float(k.sum()*DT/1000)}
    ref=expected[(case,limit,frac,hours,policy)]
    mismatch={name:{"replay":value,"archived":ref[name]} for name,value in metrics.items()
              if ((value!=ref[name]) if value is None or ref[name] is None or isinstance(value,bool) else not close(value,ref[name]))}
    # No physical residuals are excused on infeasible cases; shortage is explicitly modeled.
    bad=[n for n,r in residual.items() if r>TOL]+[n for n,ok in checks.items() if not ok]+list(mismatch)
    return {"case":case,"grid_limit_kw":float(limit),"flex_fraction":float(frac),"deadline_hours":float(hours),"policy":policy,
            "intervals":len(d),"metrics":metrics,"residuals":residual,"constraint_checks":{n:bool(ok) for n,ok in checks.items()},
            "summary_mismatches":mismatch,"failed_checks":bad}

for name in sorted(r["path"] for r in rm["files"] if r["path"].startswith("test_") and r["path"].endswith(".csv.gz")):
    frame=pd.read_csv(verify(a.revision,rm,name))
    for k,d in frame.groupby(keycols):
        record=replay(d,*k);reports.append(record)
        if record["failed_checks"]:errors.append({**dict(zip(keycols,k)),"failed_checks":record["failed_checks"]})
    print("Checked",name,"cases",len(reports),flush=True)
assert len(reports)==120 and {key(r) for r in reports}==set(expected)
counts={}
for lim in (350,600):
    subset=[r for r in reports if r["grid_limit_kw"]==lim]
    counts[str(lim)]={"cases":len(subset),"feasible":sum(r["metrics"]["feasible"] for r in subset)}
maxima={k:max(r["residuals"][k] for r in reports) for k in reports[0]["residuals"]}
result={"status":"PASS" if not errors else "FAIL","cases":len(reports),"intervals":sum(r["intervals"] for r in reports),"counts_by_grid_kw":counts,"max_residuals_by_quantity":maxima,"tolerances":{"residual_absolute":TOL,"feasibility":EPS},"failures":errors,
        "scope":"Separate AI-assisted implementation of algebraic and FIFO replay of saved EXP11b test trajectories against pinned input and summary records; no solver replay, forecast-causality proof, empirical validation, or human approval.","records":reports}
(a.out/"GEI_EXP11B_TRAJECTORY_AUDIT.json").write_text(json.dumps(result,indent=2,allow_nan=False))
print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))
assert not errors,errors
