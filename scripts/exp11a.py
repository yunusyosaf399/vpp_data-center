"""EXP11a: corrected joint oracle and independent frozen-trajectory audit.
Run on immutable EXP02c/07b/10c artifacts; no training or source-data regeneration.
"""
import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix
from experiments.exp03 import pv_profile
from experiments.exp04 import CFG, DT, VAL, WEAR

TOL=1e-5
A=np.exp(-2*DT/40)
H=-np.expm1(-2*DT/40)
SOURCE="8a7526f548bb09a0136576e3dca831c9fef17e82"
RUN="47480627524-1"

def maxabs(a):
    return float(np.max(np.abs(a))) if len(a) else 0.

def required(arr,deadline):
    """Arrival at i must be executed by end of min(i+D,n-1)."""
    a=np.cumsum(arr);n=len(a)
    if not 0<=deadline<n:raise ValueError("Invalid deadline")
    due=np.zeros(n)
    if deadline==0:due[:]=a
    else:due[deadline:]=a[:-deadline]
    due[-1]=a[-1]
    return due

def thermostat_proof(it,cap,ambient,temp0,frac):
    """Sufficient condition for exact affine thermostat, by induction."""
    qlo=it*(1-frac)+2*(ambient-24)
    qhi=cap+2*(ambient-24)
    return {"certified":bool(abs(temp0-24)<1e-9 and qlo.min()>=0 and qhi.max()<=600),
            "minimum_required_cooling_kw":float(qlo.min()),"maximum_required_cooling_kw":float(qhi.max()),
            "initial_temperature_c":float(temp0)}

def audit(f,it,cap,pv,price,ambient,cop,cfg,frac,deadline,temp0,thermostat,terminal_intervals):
    """Recompute physics from trajectory and independent inputs, no solver matrix."""
    n=len(it); x=f.executed_kwh.to_numpy(float); c=f.charge_kw.to_numpy(float)
    d=f.discharge_kw.to_numpy(float); g=f.grid_import_kw.to_numpy(float);k=f.curtailment_kw.to_numpy(float)
    u=f.unserved_kw.to_numpy(float);s=f.soc_start_kwh.to_numpy(float);e=f.soc_end_kwh.to_numpy(float)
    t=f.room_start_c.to_numpy(float);te=f.room_end_c.to_numpy(float)
    power=it*(1-frac)+x/DT
    load=f.facility_kw.to_numpy(float)
    # Cooling from independently recovered electrical load (not stored thermal residual).
    q=(load-1.05*power)*cop
    arr=it*frac*DT; cum=np.cumsum(x);back=np.cumsum(arr)-cum
    overdue=np.maximum(0,required(arr,deadline)-cum)
    ec=cfg["eta_charge"];ed=cfg["eta_discharge"];p=cfg["battery_kw"]
    lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"]
    expected_temp=A*t+H*(ambient+(power-q)/2)
    expected_q=np.clip(2*(A*t+H*(ambient+power/2)-24)/H,0,600)
    cost=g*price*DT/1000+WEAR*d*DT/ed/1000
    expected_loss=DT*((1-ec)*c+(1/ed-1)*d)
    # Independently integrate envelope heat using interval-average temperature.
    equilibrium=ambient+(power-q)/2
    tavg=equilibrium+(t-equilibrium)*H*40/(2*DT)
    th_energy=40*(te-t)-DT*(power+2*(ambient-tavg)-q)
    limit=cfg["grid_import_kw"]
    r={"bus_residual_kw":maxabs(pv+g+d-load+u-c-k),
       "soc_residual_kwh":maxabs(e-s-DT*(ec*c-d/ed)),
       "soc_continuity_kwh":maxabs(s[1:]-e[:-1]),
       "temperature_residual_c":maxabs(te-expected_temp),
       "thermal_energy_residual_kwh":maxabs(th_energy),
       "temperature_continuity_c":maxabs(t[1:]-te[:-1]),
       "initial_temperature_error_c":abs(float(t[0]-temp0)),
       "queue_residual_kwh":maxabs(back-f.backlog_kwh.to_numpy(float)),
       "deadline_reconstruction_error_kwh":maxabs(overdue-f.overdue_kwh.to_numpy(float)),
       "arrival_error_kwh":maxabs(arr-f.arrival_kwh.to_numpy(float)),
       "workload_error_kw":maxabs(power-f.scheduled_it_kw.to_numpy(float)),
       "battery_loss_error_kwh":maxabs(expected_loss-f.battery_loss_kwh.to_numpy(float)),
       "cost_error_eur":maxabs(cost-f.import_cost_eur.to_numpy(float)-f.wear_cost_eur.to_numpy(float)),
       "terminal_soc_error_kwh":float(max(abs(s[0]-lo),abs(e[-1]-lo))),
       "terminal_backlog_kwh":float(back[-1]),"max_overdue_kwh":float(overdue.max()),
       "max_room_c":float(max(t.max(),te.max())),"unserved_mwh":float(u.sum()*DT/1000),
       "objective_raw_eur":float(cost.sum()),
       "negative_price_intervals":int((price<0).sum()),
       "import_curtailment_intervals":int(((g>TOL)&(k>TOL)).sum()),
       "opposing_battery_intervals":int(((c>TOL)&(d>TOL)).sum()),
       "max_discharge_beyond_net_kw":float(np.maximum(d-np.maximum(load-pv,0),0).max()),
       "max_curtailment_beyond_surplus_kw":float(np.maximum(k-np.maximum(pv-load,0),0).max()),
       "max_capacity_excess_kw":float(np.maximum(power-cap,0).max()),
       "max_unserved_kw":float(u.max())}
    if thermostat:r["thermostat_error_kw"]=maxabs(q-expected_q)
    if terminal_intervals:
        sl=slice(-terminal_intervals,None)
        expect=np.minimum.reduce([np.full(terminal_intervals,p),np.maximum(load[sl]-pv[sl],0),np.maximum(s[sl]-lo,0)*ed/DT])
        r["terminal_charge_kw"]=maxabs(c[sl]);r["terminal_discharge_error_kw"]=maxabs(d[sl]-expect)
    assert np.isfinite(f.select_dtypes("number")).all().all()
    assert min(x.min(),c.min(),d.min(),g.min(),k.min(),u.min(),q.min(),back.min())>=-TOL
    assert max(c.max(),d.max())<=p+TOL and g.max()<=limit+TOL and q.max()<=600+TOL
    assert min(s.min(),e.min())>=lo-TOL and max(s.max(),e.max())<=hi+TOL
    errors=[v for name,v in r.items() if "residual" in name or "error" in name or "continuity" in name or "beyond" in name or "excess" in name or name=="terminal_charge_kw"]
    assert max(errors)<1e-4,r
    assert r["import_curtailment_intervals"]==r["opposing_battery_intervals"]==0,r
    r["feasible"]=bool(u.max()<=TOL and overdue.max()<=TOL and abs(back[-1])<=TOL and r["terminal_soc_error_kwh"]<=TOL and r["max_room_c"]<=27+TOL)
    return r

def solve(it,cap,pv,price,ambient,cop,temp0,cfg,frac,deadline,integer,thermal="expanded",terminal_intervals=96,time_limit=120.):
    it,cap,pv,price,ambient,cop=(np.asarray(a,float) for a in (it,cap,pv,price,ambient,cop))
    n=len(it)
    if not n or not all(len(a)==n for a in (cap,pv,price,ambient,cop)) or not np.isfinite(np.column_stack([it,cap,pv,price,ambient,cop])).all():raise ValueError("Invalid data")
    if not 0<=frac<=1 or min(it.min(),pv.min())<0 or (cap<it).any() or cop.min()<=0 or not 0<=terminal_intervals<=n:raise ValueError("Invalid parameters")
    proof=thermostat_proof(it,cap,ambient,temp0,frac)
    if thermal=="matched" and not proof["certified"]:
        return {"status":None,"message":"Affine thermostat certificate unavailable","valid_incumbent":False,"objective_eur":None,"mip_gap":None,"dual_bound_eur":None,"thermostat_certificate":proof},None
    if thermal not in ("matched","expanded"):raise ValueError("Invalid thermal policy")
    mandatory=it*(1-frac);arr=it*frac*DT;avail=np.cumsum(arr)
    # e,t store end-of-step states; z=discharge mode; y=grid import mode.
    X,B,C,D,G,K,Q,E,T,Z,Y=[np.arange(n)+j*n for j in range(11)]
    F=np.arange(4*terminal_intervals).reshape(terminal_intervals,4)+11*n
    nv=11*n+4*terminal_intervals
    lo=np.zeros(nv);hi=np.full(nv,np.inf);obj=np.zeros(nv)
    soc0=cfg["min_soc"]*cfg["battery_kwh"];socmax=cfg["max_soc"]*cfg["battery_kwh"]
    p=cfg["battery_kw"];grid=cfg["grid_import_kw"];ec=cfg["eta_charge"];ed=cfg["eta_discharge"]
    # Tight load bounds; the matched thermostat is known affine on this trace.
    if thermal=="matched":
        qmin=mandatory+2*(ambient-24);qmax=cap+2*(ambient-24)
        minload=1.05*mandatory+qmin/cop;maxload=1.05*cap+qmax/cop
    else:
        minload=1.05*mandatory;maxload=1.05*cap+600/cop
    gmax=np.minimum(grid,np.maximum(maxload+p-pv,0));kmax=np.maximum(pv-minload,0)
    dmax=np.minimum(p,np.maximum(maxload-pv,0))
    hi[X]=(cap-mandatory)*DT;lo[B]=required(arr,deadline);hi[B]=avail
    hi[C]=p;hi[D]=dmax;hi[G]=gmax;hi[K]=kmax;hi[Q]=600
    lo[E]=soc0;hi[E]=socmax;hi[E[-1]]=soc0
    if thermal=="matched":lo[T]=hi[T]=24.
    else:lo[T]=18.;hi[T]=27. # explicit illustrative expanded thermal range
    hi[Z]=1.;hi[Y]=1.;hi[F.ravel()]=1.
    # Unnecessary binary variables fixed by bounds. Keep Z free in terminal
    # deficit with zero available energy, to permit the minimum selector.
    lo[Y[kmax<=1e-10]]=1.
    hi[Y[(gmax<=1e-10)&(kmax>1e-10)]]=0.
    if terminal_intervals:hi[C[-terminal_intervals:]]=0.
    obj[G]=price*DT/1000;obj[D]=WEAR*DT/ed/1000
    rr=[];cc=[];vv=[];lb=[];ub=[]
    def row(terms,l,u):
        j=len(lb);lb.append(l);ub.append(u)
        for col,val in terms:rr.append(j);cc.append(int(col));vv.append(float(val))
    for i in range(n):
        row([(B[i],1),(X[i],-1)]+([(B[i-1],-1)] if i else []),0,0)
        rhs=1.05*mandatory[i]-pv[i]
        row([(G[i],1),(D[i],1),(C[i],-1),(K[i],-1),(X[i],-1.05/DT),(Q[i],-1/cop[i])],rhs,rhs)
        rhs0=0 if i else soc0
        row([(E[i],1),(C[i],-DT*ec),(D[i],DT/ed)]+([(E[i-1],-1)] if i else []),rhs0,rhs0)
        rhs0=H*(ambient[i]+mandatory[i]/2)+(0 if i else A*temp0)
        row([(T[i],1),(X[i],-H/(2*DT)),(Q[i],H/2)]+([(T[i-1],-A)] if i else []),rhs0,rhs0)
        # No simultaneous battery flows; if discharging, d<=load-PV.
        row([(C[i],1),(Z[i],p)],-np.inf,p)
        row([(D[i],1),(Z[i],-dmax[i])],-np.inf,0)
        m=kmax[i]
        row([(D[i],1),(X[i],-1.05/DT),(Q[i],-1/cop[i]),(Z[i],m)],-np.inf,rhs+m)
        # No simultaneous grid import and PV curtailment.
        row([(G[i],1),(Y[i],-gmax[i])],-np.inf,0)
        row([(K[i],1),(Y[i],kmax[i])],-np.inf,kmax[i])
        if i>=n-terminal_intervals:
            # Enforce exact causal final-day minimum discharge:
            # min(P, max(load-PV,0), (SOC_start-lo)*eta_d/dt).
            b0,b1,b2,b3=F[i-(n-terminal_intervals)]
            row([(j,1) for j in (b0,b1,b2,b3)],1,1)
            # surplus/zero-net branch
            mnet=max(0.,maxload[i]-pv[i])
            row([(X[i],1.05/DT),(Q[i],1/cop[i]),(b0,mnet)],-np.inf,pv[i]-1.05*mandatory[i]+mnet)
            row([(D[i],1),(b0,p)],-np.inf,p)
            # positive-net branches require discharge mode even if d=0.
            row([(b1,1),(b2,1),(b3,1),(Z[i],-1)],-np.inf,0)
            row([(D[i],1),(X[i],-1.05/DT),(Q[i],-1/cop[i]),(b1,-mnet)],rhs-mnet,np.inf)
            row([(D[i],1),(b2,-p)],0,np.inf)
            msoc=(socmax-soc0)*ed/DT
            terms=[(D[i],1),(b3,-msoc)]
            # d >= (SOC_start-lo)*ed/DT - M*(1-b3)
            if i:
                terms.append((E[i-1],-ed/DT));lower=-soc0*ed/DT-msoc
            else:lower=-msoc
            row(terms,lower,np.inf)
    mat=coo_matrix((vv,(rr,cc)),shape=(len(lb),nv)).tocsc()
    integ=np.zeros(nv,dtype=np.uint8)
    if integer:integ[np.r_[Z,Y,F.ravel()]]=1
    started=time.perf_counter()
    ans=milp(obj,integrality=integ,bounds=Bounds(lo,hi),constraints=LinearConstraint(mat,lb,ub),options={"time_limit":time_limit,"mip_rel_gap":.005})
    finite=lambda x:float(x) if x is not None and np.isfinite(x) else None
    info={"status":int(ans.status),"message":str(ans.message),"valid_incumbent":False,"objective_eur":None,"mip_gap":finite(getattr(ans,"mip_gap",None)),"dual_bound_eur":finite(getattr(ans,"mip_dual_bound",None)),"solve_seconds":time.perf_counter()-started,"thermostat_certificate":proof}
    if ans.x is None:return info,None
    v=ans.x;av=mat@v
    resid=float(max(0,np.max(np.asarray(lb)-av),np.max(av-np.asarray(ub)),np.max(lo-v),np.max(v-hi)))
    integrality_error=maxabs(v[integ==1]-np.round(v[integ==1]))
    info.update(max_matrix_violation=resid,max_integrality_error=integrality_error)
    if resid>TOL or integrality_error>TOL:return info,None
    info.update(valid_incumbent=True,objective_eur=float(ans.fun))
    if not integer:return info,None
    power=mandatory+v[X]/DT;load=1.05*power+v[Q]/cop
    start=np.r_[soc0,v[E][:-1]];temp=np.r_[temp0,v[T][:-1]]
    f=pd.DataFrame({"original_it_kw":it,"scheduled_it_kw":power,"arrival_kwh":arr,"executed_kwh":v[X],"backlog_kwh":avail-v[B],"overdue_kwh":np.maximum(0,required(arr,deadline)-v[B]),"room_start_c":temp,"room_end_c":v[T],"facility_kw":load,"cooling_kw_th":v[Q],"soc_start_kwh":start,"soc_end_kwh":v[E],"charge_kw":v[C],"discharge_kw":v[D],"grid_import_kw":v[G],"curtailment_kw":v[K],"unserved_kw":np.zeros(n),"battery_loss_kwh":DT*((1-ec)*v[C]+(1/ed-1)*v[D]),"import_cost_eur":v[G]*price*DT/1000,"wear_cost_eur":WEAR*v[D]*DT/ed/1000,"pv_available_kw":pv,"price_eur_mwh":price,"ambient_c":ambient,"cop":cop})
    check=audit(f,it,cap,pv,price,ambient,cop,cfg,frac,deadline,temp0,thermal=="matched",terminal_intervals)
    if not check["feasible"] or abs(check["objective_raw_eur"]-ans.fun)>1e-4:raise AssertionError("Independent incumbent audit failed")
    info["audit"]=check
    return info,f

def verify_inputs(root):
    manifest=json.loads((root/"manifest.json").read_text())
    assert manifest["workflow_run_id"]==RUN.split("-")[0] and manifest["source_commit"]=="9efc097165f3909cae6055bc184035b26b9d73ed"
    names=["exp02c/thermal_timeseries.csv.gz","exp07b/joint_summary.csv","exp10c/summary.json"]+[f"exp07b/timeseries_{c}_{l}.csv.gz" for c in ("H100_llm25","H100_llm75","B200_llm25","B200_llm75") for l in (350,600)]
    records={r["path"]:r for r in manifest["files"]}
    verified=[]
    for name in names:
        f=root/name;h=hashlib.sha256(f.read_bytes()).hexdigest()
        assert h==records[name]["sha256"] and f.stat().st_size==records[name]["bytes"],name
        verified.append(records[name])
    return verified

def save(fig,out,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(out/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--archive",type=Path,required=True);ap.add_argument("--out",type=Path,required=True);args=ap.parse_args()
    root=args.archive;out=args.out;out.mkdir(parents=True,exist_ok=True)
    verified=verify_inputs(root)
    thermal=pd.read_csv(root/"exp02c/thermal_timeseries.csv.gz")
    causal=pd.read_csv(root/"exp07b/joint_summary.csv")
    previous=json.loads((root/"exp10c/summary.json").read_text())["results"]
    results=[];audits=[]
    for case,d in thermal[thermal.thermal_scenario=="reference"].groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True);ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
        assert len(d)==35040 and (np.diff(ix.asi8)==900*10**9).all()
        it=d.it_kw_assumed.to_numpy()[VAL:];cap=np.maximum(float(d.it_kw_assumed.iloc[:VAL].max()),it)
        pv=pv_profile(ix,CFG["pv_kwp"])[VAL:];price=d.price_eur_mwh.to_numpy()[VAL:];ambient=d.ambient_synthetic_c.to_numpy()[VAL:];cop=d.cop_assumed.to_numpy()[VAL:]
        temp0=float(d.room_start_c.iloc[VAL]);n=len(it);assert n==7008
        for limit in (350,600):
            cfg=dict(CFG,grid_import_kw=float(limit))
            old=causal[(causal.case==case)&(causal.grid_limit_kw==limit)]
            ts=pd.read_csv(root/f"exp07b/timeseries_{case}_{limit}.csv.gz")
            for _,s in old.iterrows():
                frac=float(s.flex_fraction);dl=int(round(s.deadline_hours/DT))
                f=ts[(ts.flex_fraction==frac)&(ts.deadline_hours==s.deadline_hours)].reset_index(drop=True)
                assert len(f)==n and np.array_equal(pd.to_datetime(f.utc_start,utc=True).astype("int64").to_numpy(),ix[VAL:].asi8)
                r=audit(f,it,cap,pv,price,ambient,cop,cfg,frac,dl,temp0,True,96)
                assert r["feasible"]==bool(s.feasible),(case,limit,frac,r)
                assert abs(r["unserved_mwh"]-s.unserved_mwh)<1e-7
                if s.feasible:assert abs(r["objective_raw_eur"]-s.objective_eur)<1e-5
                audits.append({"case":case,"grid_limit_kw":limit,"flex_fraction":frac,"deadline_hours":float(s.deadline_hours),**r})
            frac,hrs=(.1,2) if limit==350 else (.3,4);dl=int(hrs/DT)
            b=old[(old.flex_fraction==frac)&(old.deadline_hours==hrs)].iloc[0]
            legacy=next(s for s in previous if s["case"]==case and s["grid_limit_kw"]==limit)
            for mode in ("expanded","matched"):
                lp,_=solve(it,cap,pv,price,ambient,cop,temp0,cfg,frac,dl,False,mode,time_limit=60.)
                mi,f=solve(it,cap,pv,price,ambient,cop,temp0,cfg,frac,dl,True,mode,time_limit=120.)
                bound=lp["objective_eur"] if lp["status"]==0 and lp["valid_incumbent"] else None
                if bound is not None and f is not None:assert bound<=mi["objective_eur"]+.01
                if mode=="matched" and b.feasible and bound is not None:assert bound<=float(b.objective_eur)+.01
                r={"case":case,"grid_limit_kw":limit,"flex_fraction":frac,"deadline_hours":hrs,"thermal_policy":mode,"lp_lower_bound_eur":bound,"lp":lp,"milp":mi,"causal_feasible":bool(b.feasible),"causal_objective_eur":float(b.objective_eur) if b.feasible else None,"legacy_milp_objective_eur":legacy["milp"]["objective_eur"]}
                results.append(r)
                if f is not None:
                    f.insert(0,"utc_start",ix[VAL:])
                    f.to_csv(out/f"oracle_{case}_{limit}_{mode}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
                print(json.dumps(r,allow_nan=False),flush=True)
                # Preserve diagnostic summaries incrementally even if runner fails later.
                (out/"partial_solver_results.json").write_text(json.dumps(results,indent=2,allow_nan=False))
    assert len(audits)==48 and len(results)==16
    pd.DataFrame(audits).to_csv(out/"frozen_causal_independent_audit.csv",index=False)
    pd.json_normalize(results).to_csv(out/"corrected_oracle_summary.csv",index=False)
    report={"frozen_run":RUN,"frozen_archive_commit":SOURCE,"verified_inputs":verified,"causal_audit":audits,"results":results,"limitations":["Full-horizon perfect foresight is not deployable. Same retrospective 73-day configurations retained for correction only.","Matched thermal policy is certified by interval-wise affine thermostat proof; unavailable if proof fails. Expanded policy can optimize temperatures between 18 and 27 C, with no terminal temperature equality; this is a different feasible set.","Both variants enforce causal battery flow and terminal discharge conventions, no export, no unmet demand; LP relaxes binary modes and is a lower bound only if solved optimally. Time-limited or missing incumbents are reported without invented feasibility.","Original dynamic capacity ceiling retained to isolate correction; it is not installed computing capacity. Workload queue is a fluid proxy. Causal shortage cases are conditional on requested execution and cooling.","Audit independently reconstructs interval temperature, heat energy, SOC, battery loss, queue and cumulative deadline, import/curtailment and objective from frozen trajectories. Not independent field validation."]}
    (out/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    (out/"partial_solver_results.json").unlink()
    plt.rcParams.update({"font.size":9,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False})
    a=pd.DataFrame(results);cases=sorted(a.case.unique());x=np.arange(4)
    fig,axs=plt.subplots(1,2,figsize=(7.09,3.4),layout="constrained")
    for ax,lim in zip(axs,(350,600)):
        e=a[(a.grid_limit_kw==lim)&(a.thermal_policy=="expanded")].set_index("case").loc[cases]
        m=a[(a.grid_limit_kw==lim)&(a.thermal_policy=="matched")].set_index("case").loc[cases]
        for j,(label,v,color) in enumerate([("Corrected expanded",[r["objective_eur"] for r in e.milp],"#009E73"),("Matched thermostat",[r["objective_eur"] for r in m.milp],"#0072B2"),("Causal",m.causal_objective_eur,"#D55E00")]):
            y=np.asarray(v,dtype=float)/1000;pos=x+(j-1)*.25
            ax.bar(pos,y,.25,label=label,color=color)
            for k,z in enumerate(y):
                if not np.isfinite(z):ax.text(pos[k],0,"N/A",rotation=90,ha="center",va="bottom",fontsize=7)
        ax.set(title=f"{lim} kW",xticks=x,xticklabels=[c.replace("_llm","\nLLM ")+"%" for c in cases],ylabel="73-day objective (kEUR)")
        ax.grid(axis="y",alpha=.15)
    axs[0].legend(frameon=False,fontsize=7)
    save(fig,out,"exp11a_corrected_benchmark")
    fig,ax=plt.subplots(figsize=(7.09,3.1),layout="constrained")
    keys=["bus_residual_kw","soc_residual_kwh","temperature_residual_c","thermal_energy_residual_kwh","queue_residual_kwh","deadline_reconstruction_error_kwh"]
    labels=["AC bus (kW)","SOC (kWh)","Temperature (°C)","Heat balance (kWh)","Queue (kWh)","Deadline (kWh)"]
    ax.barh(labels,[max(1e-16,max(r[k] for r in audits)) for k in keys],color="#0072B2");ax.set_xscale("log");ax.axvline(1e-4,color=".3",ls="--",label="Residual gate");ax.set_xlabel("Maximum absolute residual (native units)");ax.legend(frameon=False);save(fig,out,"exp11a_independent_audit")
    # No silently successful correction if any required matched solve is unresolved.
    complete=all(r["milp"]["valid_incumbent"] and r["lp_lower_bound_eur"] is not None for r in results)
    (out/"acceptance.json").write_text(json.dumps({"all_16_incumbents_and_lp_bounds_available":complete,"causal_audit_cases":len(audits),"audited_incumbents":sum(r["milp"]["valid_incumbent"] for r in results),"all_milp_gaps_at_most_0_5_percent":all(r["milp"]["mip_gap"] is not None and r["milp"]["mip_gap"]<=.00501 for r in results)},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
