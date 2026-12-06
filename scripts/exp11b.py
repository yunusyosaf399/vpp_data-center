"""EXP11b: validation-selected grid-aware causal joint scheduling.
Frozen thermal input, common fixed capacity, two common flexibility settings.
All preregistered test policies retained; no test-driven selection.
"""
import argparse,hashlib,json,time
from pathlib import Path
from collections import deque
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import linprog
from scipy.sparse import lil_matrix
from experiments.exp04 import CFG,DT,TRAIN,VAL,WEAR
from experiments.exp03 import pv_profile
from experiments.exp02c import thermal_step
from experiments.exp05b import project
from scripts.exp11a import required,save,RUN,SOURCE

HORIZON=32
REPLAN=4
FLEX=((0.,1),(.1,2),(.3,4))
POLICIES={
    "persistence_cost":dict(price_info="persistence",ramp=0.,peak=0.,reserve=0.,peak_fraction=1.,reserve_fraction=0.),
    "day_cost":dict(price_info="delivery_day",ramp=0.,peak=0.,reserve=0.,peak_fraction=1.,reserve_fraction=0.),
    "day_ramp_low":dict(price_info="delivery_day",ramp=.005,peak=0.,reserve=0.,peak_fraction=1.,reserve_fraction=0.),
    "day_ramp_high":dict(price_info="delivery_day",ramp=.02,peak=0.,reserve=0.,peak_fraction=1.,reserve_fraction=0.),
    "day_grid_reserve":dict(price_info="delivery_day",ramp=.02,peak=.05,reserve=.01,peak_fraction=.9,reserve_fraction=.25),
}
CANDIDATES=("day_ramp_low","day_ramp_high","day_grid_reserve")
EPS=1e-5
A=np.exp(-2*DT/40);B=-np.expm1(-2*DT/40)

def known_prices(price,days,i,h,mode):
    """Conservative assumption: same local delivery-day price known from midnight.
    Unpublished later-day intervals use previous-day persistence, never their realization.
    """
    if i<96 or h<1 or h>96 or i+h>len(price):raise ValueError("Invalid forecast indices")
    v=np.array(price[i-96:i-96+h],float,copy=True)
    if mode=="delivery_day":
        same=days[i:i+h]==days[i]
        # Read realized values only where explicitly assumed published.
        v[same]=price[np.arange(i,i+h)[same]]
    elif mode!="persistence":raise ValueError("Unknown price mode")
    v[0]=price[i]
    return v

def plan(it,pv,price,ambient,cop,cap,soc,last_grid,cfg,queue,frac,deadline,policy,remaining):
    n=len(it);j=np.arange(n)
    # execution (kWh), AC c/d/g/curtail/unserved (kW), energy (end kWh),
    # absolute grid change (kW), soft peak excess (kW), reserve deficit (kWh)
    X,C,D,G,K,U,E,R,P,S=[j+k*n for k in range(10)]
    nv=10*n;mandatory=it*(1-frac);arr=it*frac*DT
    # Approximate thermal forecast at 24 C, including envelope offset.
    # When baseline mandatory load implies zero cooling, use nonnegative offset
    # that maintains a nonnegative facility prediction over the modeled domain.
    factor=1.05+1/cop
    offset=np.maximum(-mandatory,2*(ambient-24))/cop
    rhs=mandatory*factor+offset-pv
    eq=lil_matrix((2*n,nv));beq=np.r_[rhs,np.zeros(n)]
    lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"]
    p=cfg["battery_kw"];gmax=cfg["grid_import_kw"]
    ec=cfg["eta_charge"];ed=cfg["eta_discharge"]
    for i in j:
        for col,val in ((X[i],-factor[i]/DT),(C[i],-1),(D[i],1),(G[i],1),(K[i],-1),(U[i],1)):eq[i,col]=val
        for col,val in ((E[i],1),(C[i],-DT*ec),(D[i],DT/ed)):eq[n+i,col]=val
        if i:eq[n+i,E[i-1]]=-1
        else:beq[n+i]=soc
    pending=sum(v for _,v in queue)
    available=pending+np.cumsum(arr)
    due=np.array([sum(v for d,v in queue if d<=i)+arr[:max(0,i-deadline+1)].sum() for i in j])
    if n==remaining:due[-1]=available[-1]
    ub=lil_matrix((6*n,nv));bub=np.zeros(6*n)
    target_peak=policy["peak_fraction"]*gmax
    target_reserve=lo+policy["reserve_fraction"]*(hi-lo)
    for i in j:
        ub[i,X[:i+1]]=1;bub[i]=available[i]
        ub[n+i,X[:i+1]]=-1;bub[n+i]=-due[i]
        # R >= |g_i - g_(i-1)|, anchored to most recent realized grid.
        ub[2*n+i,G[i]]=1;ub[2*n+i,R[i]]=-1
        ub[3*n+i,G[i]]=-1;ub[3*n+i,R[i]]=-1
        if i:ub[2*n+i,G[i-1]]=-1;ub[3*n+i,G[i-1]]=1
        else:bub[2*n+i]=last_grid;bub[3*n+i]=-last_grid
        ub[4*n+i,G[i]]=1;ub[4*n+i,P[i]]=-1;bub[4*n+i]=target_peak
        ub[5*n+i,E[i]]=-1;ub[5*n+i,S[i]]=-1
        # Do not penalize reserve in common final-day inventory drain.
        bub[5*n+i]=-(target_reserve if remaining-i>96 else lo)
    bounds=[(0,max(0.,(cap-mandatory[i])*DT)) for i in j]
    bounds += [(0,p if remaining-i>96 else 0.) for i in j]
    bounds += [(0,p)]*n+[(0,gmax)]*n+[(0,float(v)) for v in pv]+[(0,None)]*n+[(lo,hi)]*n
    bounds += [(0,gmax)]*n+[(0,gmax)]*n+[(0,hi-lo)]*n
    if n==remaining:bounds[7*n-1]=(lo,lo)
    obj=np.zeros(nv);obj[G]=price*DT/1000;obj[D]=WEAR*DT/ed/1000;obj[U]=1000*DT
    obj[C]=1e-5;obj[X]=-1e-6
    obj[R]=policy["ramp"];obj[P]=policy["peak"];obj[S]=policy["reserve"]
    ans=linprog(obj,A_ub=ub.tocsr(),b_ub=bub,A_eq=eq.tocsr(),b_eq=beq,bounds=bounds,method="highs")
    if not ans.success:return None,int(ans.status),0,0
    v=ans.x
    return np.column_stack([v[X],v[C],v[D],v[G]]),int(ans.status),int(((v[C]>EPS)&(v[D]>EPS)).sum()),int(((v[G]>EPS)&(v[K]>EPS)).sum())

def evaluate(s,first,stop,cfg,cap,frac,hours,policy):
    it,pv,price,ambient,cop,days=(s[k] for k in ("it","pv","price","ambient","cop","days"))
    n=stop-first;deadline=int(hours/DT)
    lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"]
    soc=lo;temp=float(s["room"][first]);queue=deque();rows=[]
    previous=min(cfg["grid_import_kw"],max(0.,float(s["facility"][first-1]-pv[first-1])))
    fallback=plans=opposing=coincident=0;times=[];overrides=0
    for k in range(n):
        i=first+k;remaining=n-k
        if k%REPLAN==0:
            h=min(HORIZON,remaining)
            f_it=it[i-672:i-672+h].copy();f_it[0]=it[i]
            f_p=known_prices(price,days,i,h,policy["price_info"])
            f_amb=ambient[i-96:i-96+h].copy();f_amb[0]=ambient[i]
            f_cop=cop[i-96:i-96+h].copy();f_cop[0]=cop[i]
            start=time.perf_counter()
            z,status,op,co=plan(f_it,pv[i:i+h],f_p,f_amb,f_cop,cap,soc,previous,cfg,[(max(0,d-k),v) for d,v in queue],frac,deadline,policy,remaining)
            times.append(time.perf_counter()-start);plans+=1;opposing+=op;coincident+=co
        j=k%REPLAN
        arrival=it[i]*frac*DT
        if arrival>0:queue.append((min(n-1,k+deadline),arrival))
        backlog=sum(v for _,v in queue);due=sum(v for d,v in queue if d<=k)
        mandatory=it[i]*(1-frac);room=max(0.,(cap-mandatory)*DT)
        # Mandatory overload is explicitly infeasible, never concealed by raising capacity.
        overload=max(0.,mandatory-cap)
        requested=arrival if z is None else z[j,0]
        fallback+=int(z is None)
        if remaining<=deadline+1:requested=room
        execute=min(backlog,room,max(due,requested))
        left=execute
        while queue and left>1e-9:
            d,v=queue.popleft();take=min(v,left);left-=take
            if v-take>1e-9:queue.appendleft((d,v-take))
        backlog=sum(v for _,v in queue);overdue=sum(v for d,v in queue if d<=k)
        power=mandatory+execute/DT
        te,q,_,_,_=thermal_step(temp,ambient[i],power,40.,2.,600.,24.)
        load=1.05*power+q/cop[i]
        req_c,req_d=(0.,0.) if z is None else z[j,1:3]
        nxt,c,d,g,curt,u,res,loss=project(load,pv[i],soc,cfg,req_c,req_d,remaining<=96)
        overrides+=int(abs(c-req_c)>EPS or abs(d-req_d)>EPS)
        rows.append([it[i],power,arrival,execute,backlog,overdue,temp,te,q,load,soc,nxt,c,d,g,curt,u,loss,overload,req_c,req_d,g*DT*price[i]/1000,WEAR*d*DT/cfg["eta_discharge"]/1000])
        previous=g;soc=nxt;temp=te
    f=pd.DataFrame(rows,columns="original_it_kw scheduled_it_kw arrival_kwh executed_kwh backlog_kwh overdue_kwh room_start_c room_end_c cooling_kw_th facility_kw soc_start_kwh soc_end_kwh charge_kw discharge_kw grid_import_kw curtailment_kw unserved_kw battery_loss_kwh mandatory_overload_kw requested_charge_kw requested_discharge_kw import_cost_eur wear_cost_eur".split())
    f.insert(0,"utc_start",s["ix"][first:stop]);f["pv_available_kw"]=pv[first:stop];f["price_eur_mwh"]=price[first:stop];f["ambient_c"]=ambient[first:stop];f["cop"]=cop[first:stop]
    a=independent(f,cfg,cap,frac,deadline,float(s["room"][first]))
    g=f.grid_import_kw.to_numpy();ramp=np.abs(np.diff(g))/DT
    raw=float(f.import_cost_eur.sum()+f.wear_cost_eur.sum())
    r={**a,"objective_eur":raw if a["feasible"] else None,"raw_import_plus_wear_eur":raw,
        "peak_grid_kw":float(g.max()),"p95_grid_kw":float(np.quantile(g,.95)),"p95_abs_ramp_kw_h":float(np.quantile(ramp,.95)),
        "max_abs_ramp_kw_h":float(ramp.max()),"grid_total_variation_kw":float(np.abs(np.diff(g)).sum()),
        "equivalent_full_cycles":float(f.discharge_kw.sum()*DT/cfg["eta_discharge"]/cfg["battery_kwh"]),
        "shifted_it_mwh":float(np.abs(f.scheduled_it_kw-f.original_it_kw).sum()*DT/2000),
        "curtailed_pv_mwh":float(f.curtailment_kw.sum()*DT/1000),
        "reserve_shortfall_intervals":int((f.soc_end_kwh.iloc[:-96]<lo+.25*(hi-lo)-EPS).sum()),
        "peak_target_excess_intervals":int((g>.9*cfg["grid_import_kw"]+EPS).sum()),
        "fallback_intervals":fallback,"optimization_plans":plans,"plan_opposing_battery_intervals":opposing,"plan_import_curtailment_intervals":coincident,
        "action_projection_intervals":overrides,"mean_solver_seconds":float(np.mean(times)),"p95_solver_seconds":float(np.quantile(times,.95))}
    return r,f

def independent(f,cfg,cap,frac,deadline,temp0):
    """Algebraic replay from saved actual (not forecast) flows."""
    assert np.isfinite(f.select_dtypes("number")).all().all()
    v=lambda k:f[k].to_numpy(float)
    c,d,g,k,u,pv=(v(x) for x in ("charge_kw","discharge_kw","grid_import_kw","curtailment_kw","unserved_kw","pv_available_kw"))
    start,end,t,te,q,load,it,power,x=(v(x) for x in ("soc_start_kwh","soc_end_kwh","room_start_c","room_end_c","cooling_kw_th","facility_kw","original_it_kw","scheduled_it_kw","executed_kwh"))
    amb,cop,price=(v(x) for x in ("ambient_c","cop","price_eur_mwh"))
    lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"];p=cfg["battery_kw"]
    ec=cfg["eta_charge"];ed=cfg["eta_discharge"];limit=cfg["grid_import_kw"]
    arr=it*frac*DT;cum=np.cumsum(x);back=np.cumsum(arr)-cum;overdue=np.maximum(0,required(arr,deadline)-cum)
    equilibrium=amb+(power-q)/2;tavg=equilibrium+(t-equilibrium)*B*40/(2*DT)
    loss=DT*((1-ec)*c+(1/ed-1)*d)
    expected_terminal=np.minimum.reduce([np.full(96,p),np.maximum(load[-96:]-pv[-96:],0),np.maximum(start[-96:]-lo,0)*ed/DT])
    absmax=lambda a:float(np.max(np.abs(a)))
    errors={"bus_kw":absmax(pv+g+d-load+u-c-k),"soc_kwh":absmax(end-start-DT*(ec*c-d/ed)),
        "soc_continuity_kwh":absmax(start[1:]-end[:-1]),"initial_soc_kwh":abs(start[0]-lo),
        "thermal_c":absmax(te-A*t-B*equilibrium),"thermal_energy_kwh":absmax(40*(te-t)-DT*(power+2*(amb-tavg)-q)),
        "temperature_continuity_c":absmax(t[1:]-te[:-1]),"initial_temperature_c":abs(t[0]-temp0),
        "thermostat_kw":absmax(q-np.clip(2*(A*t+B*(amb+power/2)-24)/B,0,600)),
        "facility_kw":absmax(load-1.05*power-q/cop),"queue_kwh":absmax(back-v("backlog_kwh")),
        "deadline_kwh":absmax(overdue-v("overdue_kwh")),"arrivals_kwh":absmax(arr-v("arrival_kwh")),
        "scheduled_it_kw":absmax(power-it*(1-frac)-x/DT),"battery_loss_kwh":absmax(loss-v("battery_loss_kwh")),
        "cost_eur":absmax(g*price*DT/1000+WEAR*d*DT/ed/1000-v("import_cost_eur")-v("wear_cost_eur")),
        "terminal_charge_kw":absmax(c[-96:]),"terminal_dispatch_kw":absmax(d[-96:]-expected_terminal)}
    if max(errors.values())>1e-4:raise AssertionError(errors)
    assert min(c.min(),d.min(),g.min(),k.min(),u.min(),x.min(),back.min(),q.min())>=-EPS
    assert max(c.max(),d.max())<=p+EPS and g.max()<=limit+EPS and q.max()<=600+EPS
    assert min(start.min(),end.min())>=lo-EPS and max(start.max(),end.max())<=hi+EPS
    assert not ((c>EPS)&(d>EPS)).any() and not ((g>EPS)&(k>EPS)).any()
    assert (d<=np.maximum(load-pv,0)+EPS).all() and (k<=np.maximum(pv-load,0)+EPS).all()
    overload=np.maximum(it*(1-frac)-cap,0)
    assert absmax(overload-v("mandatory_overload_kw"))<EPS
    assert (power<=cap+overload+EPS).all()
    terminal_soc=abs(float(end[-1]-lo));max_room=float(max(t.max(),te.max()))
    feasible=bool(u.max()<=EPS and overdue.max()<=EPS and abs(back[-1])<=EPS and terminal_soc<=EPS and max_room<=27+EPS and overload.max()<=EPS)
    return {"feasible":feasible,"unserved_mwh":float(u.sum()*DT/1000),"unserved_intervals":int((u>EPS).sum()),"max_unserved_kw":float(u.max()),"max_overdue_kwh":float(overdue.max()),
            "overdue_intervals":int((overdue>EPS).sum()),"max_backlog_kwh":float(back.max()),"terminal_backlog_kwh":float(back[-1]),"terminal_soc_error_kwh":terminal_soc,
            "max_room_c":max_room,"mandatory_overload_mwh":float(overload.sum()*DT/1000),"max_mandatory_overload_kw":float(overload.max()),"max_audit_residual":max(errors.values()),"audit":errors}

def select_policy(rows):
    """Global validation-only choice, no selection by test or per grid."""
    df=pd.DataFrame(rows)
    base=df[df.policy=="day_cost"].set_index(["case","grid_limit_kw","flex_fraction","deadline_hours"])
    records=[]
    for name in CANDIDATES:
        g=df[df.policy==name];scores=[]
        for r in g.itertuples():
            b=base.loc[(r.case,r.grid_limit_kw,r.flex_fraction,r.deadline_hours)]
            if r.feasible and b.feasible:
                # Equal weight relative cost and P95 ramp, not a physical tariff.
                scores.append(.5*r.objective_eur/max(abs(b.objective_eur),1)+.5*r.p95_abs_ramp_kw_h/max(b.p95_abs_ramp_kw_h,1))
        rec={"policy":name,"feasible_count":int(g.feasible.sum()),"unserved_mwh":float(g.unserved_mwh.sum()),"jointly_feasible_pairs":len(scores),
             "mean_normalized_cost_ramp_score":float(np.mean(scores)) if scores else None}
        records.append(rec)
    best=min(records,key=lambda r:(-r["feasible_count"],r["unserved_mwh"],-r["jointly_feasible_pairs"],r["mean_normalized_cost_ramp_score"] if r["mean_normalized_cost_ramp_score"] is not None else float("inf"),r["policy"]))
    return best["policy"],records

def pair_table(rows):
    d=pd.DataFrame(rows);base=d[d.policy=="day_cost"].set_index(["case","grid_limit_kw","flex_fraction","deadline_hours"])
    pairs=[]
    for r in d.itertuples():
        if r.policy=="day_cost":continue
        b=base.loc[(r.case,r.grid_limit_kw,r.flex_fraction,r.deadline_hours)]
        valid=bool(r.feasible and b.feasible)
        pairs.append(dict(case=r.case,grid_limit_kw=r.grid_limit_kw,flex_fraction=r.flex_fraction,deadline_hours=r.deadline_hours,policy=r.policy,both_feasible=valid,baseline_feasible=bool(b.feasible),policy_feasible=bool(r.feasible),cost_delta_eur=float(r.objective_eur-b.objective_eur) if valid else None,cost_delta_pct=float(100*(r.objective_eur-b.objective_eur)/b.objective_eur) if valid and b.objective_eur else None,ramp_delta_kw_h=float(r.p95_abs_ramp_kw_h-b.p95_abs_ramp_kw_h) if valid else None,ramp_delta_pct=float(100*(r.p95_abs_ramp_kw_h-b.p95_abs_ramp_kw_h)/b.p95_abs_ramp_kw_h) if valid and b.p95_abs_ramp_kw_h else None,unserved_delta_mwh=float(r.unserved_mwh-b.unserved_mwh)))
    return pairs

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--archive",type=Path,required=True);ap.add_argument("--out",type=Path,required=True);a=ap.parse_args();out=a.out;out.mkdir(parents=True,exist_ok=True)
    mf=json.loads((a.archive/"manifest.json").read_text());assert mf["workflow_run_id"]=="47480627524" and mf["source_commit"]=="9efc097165f3909cae6055bc184035b26b9d73ed"
    name="exp02c/thermal_timeseries.csv.gz";entry=next(r for r in mf["files"] if r["path"]==name);f=a.archive/name
    assert hashlib.sha256(f.read_bytes()).hexdigest()==entry["sha256"] and f.stat().st_size==entry["bytes"]
    d=pd.read_csv(f);d=d[d.thermal_scenario=="reference"];series={}
    for case,g in d.groupby("case"):
        g=g.sort_values("utc_start").reset_index(drop=True);ix=pd.DatetimeIndex(pd.to_datetime(g.utc_start,utc=True))
        assert len(ix)==35040 and (np.diff(ix.asi8)==900*10**9).all()
        series[case]={"ix":ix,"it":g.it_kw_assumed.to_numpy(float),"pv":pv_profile(ix,CFG["pv_kwp"]),"price":g.price_eur_mwh.to_numpy(float),"ambient":g.ambient_synthetic_c.to_numpy(float),"cop":g.cop_assumed.to_numpy(float),"room":g.room_start_c.to_numpy(float),"facility":g.facility_kw_modeled.to_numpy(float),"days":ix.tz_convert("Europe/Berlin").strftime("%Y-%m-%d").to_numpy()}
    assert len(series)==4
    # Fixed common installed-capacity proxy, derived only from training prefix.
    cap=float(np.ceil(1.1*max(s["it"][:TRAIN].max() for s in series.values())/10)*10)
    val=[];test=[]
    for case,s in series.items():
        for lim in (350.,600.):
            for frac,h in FLEX[1:]:
                for pol in ("day_cost",*CANDIDATES):
                    r,_=evaluate(s,TRAIN,VAL,dict(CFG,grid_import_kw=lim),cap,frac,h,POLICIES[pol])
                    r.update(case=case,grid_limit_kw=lim,flex_fraction=frac,deadline_hours=h,policy=pol);val.append(r)
            print("Validation completed",case,lim,flush=True)
            pd.json_normalize(val).to_csv(out/"validation_summary.csv",index=False)
    assert len(val)==64
    selected,selection=select_policy(val)
    (out/"validation_selection.json").write_text(json.dumps({"selected":selected,"candidates":selection,"it_capacity_kw":cap,"policies":POLICIES},indent=2,allow_nan=False))
    for case,s in series.items():
        for lim in (350.,600.):
            frames=[]
            for frac,h in FLEX:
                for pol,p in POLICIES.items():
                    r,f=evaluate(s,VAL,len(s["it"]),dict(CFG,grid_import_kw=lim),cap,frac,h,p)
                    r.update(case=case,grid_limit_kw=lim,flex_fraction=frac,deadline_hours=h,policy=pol,selected_by_validation=bool(pol==selected))
                    test.append(r)
                    f["case"]=case;f["grid_limit_kw"]=lim;f["flex_fraction"]=frac;f["deadline_hours"]=h;f["policy"]=pol;frames.append(f)
            pd.concat(frames,ignore_index=True).to_csv(out/f"test_{case}_{int(lim)}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
            pd.json_normalize(test).to_csv(out/"test_summary.csv",index=False)
            print("Test completed",case,lim,flush=True)
    assert len(test)==120
    pairs=pair_table(test);pd.DataFrame(pairs).to_csv(out/"paired_comparison.csv",index=False)
    report={"frozen_run":RUN,"frozen_archive_commit":SOURCE,"verified_input":entry,"it_capacity_kw":cap,"policies":POLICIES,"selected_policy":selected,"validation_selection":selection,"validation_cases":len(val),"test_cases":len(test),"validation_results":val,"test_results":test,"pairs":pairs,"limitations":["Conservative same-local-delivery-day price availability from midnight is an explicit information assumption; unknown later delivery days use historical persistence. No actual spot bid or imbalance settlement modeled.","Fixed common IT capacity is an assumed training-derived proxy (110% of maximum training IT rounded up to 10 kW). Mandatory overload is flagged infeasible, not treated as delivered work.","Rolling LP uses approximate thermal forecast and relaxed planning flows; actual physical projection can change plans. Soft ramp, peak and reserve penalties do not guarantee realized caps or service. Final 24 h uses common no-charge greedy discharge.","Validation selects one global grid-aware configuration over both grid limits and both flexible settings. All five predefined test policies, three flexible settings and eight scenario/limit combinations disclosed. Reused evaluation remains exploratory, not an untouched external holdout.","No cost comparison for infeasible pairs. Synthetic workloads, ambient and PV retained; no job-level service guarantee or site validation."]} 
    (out/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    plt.rcParams.update({"font.size":9,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False})
    df=pd.DataFrame(test);cases=sorted(df.case.unique());colors={"day_cost":"#777777","day_ramp_low":"#56B4E9","day_ramp_high":"#0072B2","day_grid_reserve":"#009E73","persistence_cost":"#D55E00"}
    fig,axs=plt.subplots(2,2,figsize=(7.09,5.4),layout="constrained")
    for ax,case in zip(axs.flat,cases):
        g=df[(df.case==case)&(df.grid_limit_kw==600)&(df.flex_fraction==.3)]
        for row in g.itertuples():
            if row.feasible:ax.scatter(row.p95_abs_ramp_kw_h,row.objective_eur/1000,c=colors[row.policy],marker="D" if row.policy==selected else "o",label=row.policy.replace("_"," "))
        ax.set(title=case.replace("_llm"," LLM ")+"%",xlabel="P95 absolute ramp (kW/h)",ylabel="Feasible cost (kEUR)");ax.grid(alpha=.15)
    axs[0,0].legend(frameon=False,fontsize=6)
    save(fig,out,"exp11b_cost_ramp_tradeoff")
    fig,axs=plt.subplots(1,2,figsize=(7.09,3.3),layout="constrained")
    for ax,frac in zip(axs,(.1,.3)):
        g=df[(df.grid_limit_kw==350)&(df.flex_fraction==frac)]
        for j,pol in enumerate(("day_cost",selected)):
            v=g[g.policy==pol].set_index("case").loc[cases]
            ax.bar(np.arange(4)+(j-.5)*.34,v.unserved_mwh,.34,color=colors[pol],label=pol.replace("_"," "))
            for i,r in enumerate(v.itertuples()):
                if not r.feasible:ax.text(i+(j-.5)*.34,r.unserved_mwh,"!",ha="center",va="bottom",fontsize=9)
        ax.set(title=f"{int(frac*100)}% flexible; ! infeasible",xticks=np.arange(4),xticklabels=[c.replace("_llm","\nLLM ")+"%" for c in cases],ylabel="Unserved demand (MWh)");ax.grid(axis="y",alpha=.15)
    axs[0].legend(frameon=False,fontsize=7);save(fig,out,"exp11b_restricted_grid_reliability")
    fig,axs=plt.subplots(1,2,figsize=(7.09,3.3),layout="constrained")
    for ax,lim in zip(axs,(350,600)):
        g=df[(df.grid_limit_kw==lim)&(df.flex_fraction==.3)]
        for j,pol in enumerate(("persistence_cost","day_cost",selected)):
            v=g[g.policy==pol].set_index("case").loc[cases]
            y=pd.to_numeric(v.objective_eur,errors="coerce").to_numpy(float)/1000;pos=np.arange(4)+(j-1)*.25
            ax.bar(pos,y,.25,color=colors[pol],label=pol.replace("_"," "))
            for i,z in enumerate(y):
                if not np.isfinite(z):ax.text(pos[i],0,"N/A",rotation=90,fontsize=6,ha="center",va="bottom")
        ax.set(title=f"{lim} kW; 30%/4 h",xticks=np.arange(4),xticklabels=[c.replace("_llm","\nLLM ")+"%" for c in cases],ylabel="Feasible cost (kEUR)");ax.grid(axis="y",alpha=.15)
    axs[0].legend(frameon=False,fontsize=7);save(fig,out,"exp11b_price_information_ablation")
    return 0
if __name__=="__main__":raise SystemExit(main())
