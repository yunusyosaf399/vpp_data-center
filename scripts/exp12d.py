import argparse,json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import scripts.exp11b as b

def rule(it,pv,price,ambient,cop,cap,soc,last_grid,cfg,queue,frac,deadline,policy,remaining):
    # Immediate workload execution; PV surplus charging and deficit discharge.
    # No future prices or loads used to select battery actions.
    n=len(it);z=np.zeros((n,4));e=soc
    lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"]
    for i in range(n):
        z[i,0]=it[i]*frac*b.DT
        load=1.05*it[i]+max(0,it[i]+2*(ambient[i]-24))/cop[i]
        net=load-pv[i]
        c=min(cfg["battery_kw"],max(0,-net),max(0,hi-e)/(b.DT*cfg["eta_charge"])) if remaining-i>96 else 0
        d=min(cfg["battery_kw"],max(0,net),max(0,e-lo)*cfg["eta_discharge"]/b.DT)
        z[i,1:]=c,d,max(0,net+c-d)
        e+=b.DT*(c*cfg["eta_charge"]-d/cfg["eta_discharge"])
    return z,0,0,0

def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--pilot",type=Path,required=True);p.add_argument("--sensitivity",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    name="exp02c/thermal_timeseries.csv.gz";f=a.archive/name;m=json.loads((a.archive/"manifest.json").read_text());assert hashlib.sha256(f.read_bytes()).hexdigest()==next(r["sha256"] for r in m["files"] if r["path"]==name)
    d=pd.read_csv(f);d=d[d.thermal_scenario=="reference"];rows=[]
    original=b.plan;b.plan=rule;old=b.REPLAN;b.REPLAN=1
    try:
        for case,g in d.groupby("case"):
            g=g.sort_values("utc_start");ix=pd.DatetimeIndex(pd.to_datetime(g.utc_start,utc=True))
            s=dict(ix=ix,it=g.it_kw_assumed.to_numpy(float),pv=b.pv_profile(ix,b.CFG["pv_kwp"]),price=g.price_eur_mwh.to_numpy(float),ambient=g.ambient_synthetic_c.to_numpy(float),cop=g.cop_assumed.to_numpy(float),room=g.room_start_c.to_numpy(float),facility=g.facility_kw_modeled.to_numpy(float),days=ix.tz_convert("Europe/Berlin").strftime("%Y-%m-%d").to_numpy())
            for lim in (350.,600.):
                r,frame=b.evaluate(s,b.VAL,b.VAL+28*96,dict(b.CFG,grid_import_kw=lim),440.,0.,1,b.POLICIES["day_cost"])
                r.update(case=case,grid_limit_kw=lim,flex_fraction=0.,policy="pv_self_consumption",solver="rule")
                rows.append(r);frame.to_csv(a.out/f"rule_{case}_{int(lim)}.csv.gz",index=False,compression="gzip")
    finally:b.plan=original;b.REPLAN=old
    assert len(rows)==8
    pilot=pd.DataFrame(json.loads((a.pilot/"summary.json").read_text()))
    allrows=pd.concat([pd.DataFrame(rows),pilot],ignore_index=True);allrows.to_csv(a.out/"all_dispatch.csv",index=False)
    pairs=[]
    for r in pilot.itertuples():
        q=next(x for x in rows if x["case"]==r.case and x["grid_limit_kw"]==r.grid_limit_kw)
        ok=q["feasible"] and r.feasible
        pairs.append(dict(case=r.case,grid_limit_kw=r.grid_limit_kw,flex_fraction=r.flex_fraction,policy=r.policy,solver=r.solver,both_feasible=ok,rule_feasible=q["feasible"],candidate_feasible=r.feasible,cost_delta_eur=r.objective_eur-q["objective_eur"] if ok else None,ramp_delta_kw_h=r.p95_abs_ramp_kw_h-q["p95_abs_ramp_kw_h"] if ok else None,shortage_delta_mwh=r.unserved_mwh-q["unserved_mwh"]))
    pd.DataFrame(pairs).to_csv(a.out/"rule_pairs.csv",index=False)
    sens=pd.concat([pd.read_csv(f) for f in sorted(a.sensitivity.glob("*/sensitivity.csv"))],ignore_index=True);assert len(sens)==120
    sens.to_csv(a.out/"sensitivity_all.csv",index=False)
    summary=sens.groupby(["grid_limit_kw","flex_fraction","alpha"]).agg(feasible=("feasible","sum"),shortage_mwh=("unserved_mwh","sum"),mean_ramp=("p95_abs_ramp_kw_h","mean")).reset_index()
    summary.to_csv(a.out/"sensitivity_summary.csv",index=False);print(summary.to_string(index=False),flush=True)
    print("Rule feasible",sum(r["feasible"] for r in rows),"/8",flush=True)
if __name__=="__main__":main()
