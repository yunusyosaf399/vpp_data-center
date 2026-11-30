"""EXP05: perfect-foresight MILP battery-dispatch benchmark (not a causal policy)."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix
from experiments.exp01 import ROOT
from experiments.exp04 import CFG, DT, WEAR
OUT=ROOT/"results"/"exp05"

def solve_dispatch(load,pv,price,cfg,wear=WEAR,terminal_intervals=96,time_limit=90.,initial_soc=None,target_soc=None):
    load,pv,price=(np.asarray(a,dtype=float) for a in (load,pv,price))
    n=len(load)
    if n==0 or not (load.shape==pv.shape==price.shape==(n,)) or not np.isfinite(np.column_stack([load,pv,price])).all() or min(load.min(),pv.min(),wear)<0:
        raise ValueError("Invalid input")
    limit=cfg["grid_import_kw"]; p=cfg["battery_kw"]; cap=cfg["battery_kwh"]
    ec=cfg["eta_charge"];ed=cfg["eta_discharge"];lo=cap*cfg["min_soc"];hi=cap*cfg["max_soc"]
    if not (0<ec<=1 and 0<ed<=1 and 0<=lo<=hi<=cap and min(p,limit)>=0 and 0<=terminal_intervals<=n):
        raise ValueError("Invalid physical constraints")
    initial=lo if initial_soc is None else float(initial_soc)
    target=lo if target_soc is None else float(target_soc)
    if not (lo-1e-7<=initial<=hi+1e-7 and lo<=target<=hi):raise ValueError("Invalid boundary SOC")
    initial=float(np.clip(initial,lo,hi))
    t=np.arange(n); C=t; D=n+t; G=2*n+t; K=3*n+t; E=4*n+np.arange(n+1); Z=5*n+1+t; nv=6*n+1
    net=load-pv; deficit=np.maximum(net,0);surplus=np.maximum(-net,0)
    # Same power conventions as EXP04: no discharge into PV surplus, no export,
    # curtail PV only when available PV exceeds demand plus charging.
    chmax=np.minimum(p,np.maximum(limit-net,0))
    if terminal_intervals:chmax[-terminal_intervals:]=0.
    dismax=np.minimum(p,deficit)
    gridmax=np.where(net>=0,limit,np.minimum(limit,np.maximum(chmax-surplus,0)))
    lower=np.zeros(nv);upper=np.zeros(nv)
    upper[C]=chmax;upper[D]=dismax;upper[G]=gridmax;upper[K]=surplus
    lower[E]=lo;upper[E]=hi;lower[E[[0,-1]]]=[initial,target];upper[E[[0,-1]]]=[initial,target];upper[Z]=1
    objective=np.zeros(nv);objective[G]=price*DT/1000;objective[D]=wear*DT/ed/1000
    integer=np.zeros(nv,dtype=np.uint8);integer[Z]=1
    rr=[];cc=[];vv=[];lb=[];ub=[]
    def block(columns,values,low,high):
        start=len(lb)
        for col,val in zip(columns,values):
            rr.extend(range(start,start+n));cc.extend(col.tolist());vv.extend(np.broadcast_to(val,(n,)).tolist())
        lb.extend(np.broadcast_to(low,(n,)).tolist());ub.extend(np.broadcast_to(high,(n,)).tolist())
    # PV + import + discharge = load + charge + curtailment.
    block([G,D,C,K],[1,1,-1,-1],net,net)
    block([E[1:],E[:-1],C,D],[1,-1,-DT*ec,DT/ed],0,0)
    # Deficit intervals: z=1 charge or z=0 discharge.
    # Surplus intervals: z=1 import or z=0 curtail; discharge already zero.
    a=np.where(net>=0,chmax,gridmax);b=np.where(net>=0,dismax,surplus)
    block([np.where(net>=0,C,G),Z],[1,-a],-np.inf,0)
    block([np.where(net>=0,D,K),Z],[1,b],-np.inf,b)
    mat=coo_matrix((vv,(rr,cc)),shape=(len(lb),nv)).tocsc()
    ans=milp(objective,integrality=integer,bounds=Bounds(lower,upper),constraints=LinearConstraint(mat,np.array(lb),np.array(ub)),options={"time_limit":time_limit,"mip_rel_gap":0.001})
    def finite(x):
        return float(x) if x is not None and np.isfinite(x) else None
    info={"solver_status":int(ans.status),"solver_message":str(ans.message),"relative_mip_gap":finite(getattr(ans,"mip_gap",None)),"dual_bound_eur":finite(getattr(ans,"mip_dual_bound",None)),"incumbent_available":bool(ans.x is not None),"optimal_within_solver_tolerance":bool(ans.status==0)}
    if ans.x is None:return info,None
    x=ans.x;ch=x[C];dis=x[D];imp=x[G];curt=x[K];soc=x[E]
    # Independently validate the incumbent rather than trusting a solver status alone.
    residual=pv+imp+dis-load-ch-curt
    loss=DT*((1-ec)*ch+(1/ed-1)*dis)
    balance=float((pv.sum()+imp.sum()-curt.sum()-load.sum())*DT-loss.sum()-(soc[-1]-soc[0]))
    tol=1e-5
    if max(np.max(np.abs(residual)),np.max(np.abs(np.diff(soc)-DT*(ec*ch-dis/ed))),np.max(lower-x),np.max(x-upper),np.max(np.abs(x[Z]-np.rint(x[Z]))),abs(soc[-1]-target),abs(soc[0]-initial))>tol or abs(balance)>1e-3:
        raise AssertionError("Invalid MILP incumbent")
    if ((ch>tol)&(dis>tol)).any() or ((imp>tol)&(curt>tol)).any():raise AssertionError("Opposing flows")
    if (dis>deficit+tol).any() or (curt>surplus+tol).any():raise AssertionError("Invalid PV allocation")
    cost=imp*DT*price/1000;dc=dis*DT/ed/1000;obj=float(cost.sum()+wear*dc.sum())
    if abs(obj-ans.fun)>1e-4:raise AssertionError("Objective mismatch")
    info.update(objective_eur=obj,import_cost_eur=float(cost.sum()),wear_cost_eur=float(wear*dc.sum()),grid_import_mwh=float(imp.sum()*DT/1000),peak_import_kw=float(imp.max()),equivalent_full_cycles=float(dc.sum()*1000/cap) if cap else 0.,curtailed_mwh=float(curt.sum()*DT/1000),battery_loss_mwh=float(loss.sum()/1000),terminal_soc_kwh=float(soc[-1]),max_bus_residual_kw=float(np.abs(residual).max()),horizon_balance_residual_kwh=balance,unserved_mwh=0.)
    frame=pd.DataFrame({"facility_kw":load,"pv_available_kw":pv,"price_eur_mwh":price,"charge_kw":ch,"discharge_kw":dis,"grid_import_kw":imp,"curtailment_kw":curt,"soc_start_kwh":soc[:-1],"soc_end_kwh":soc[1:],"bus_residual_kw":residual,"battery_loss_kwh":loss,"import_cost_eur":cost,"wear_cost_eur":wear*dc})
    return info,frame

def save(fig,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    old=ROOT/"results"/"exp04"
    baseline=pd.read_csv(old/"test_summary.csv")
    results=[];frames=[]
    for limit in (600.,350.):
        d=pd.read_csv(old/f"test_timeseries_grid{int(limit)}.csv.gz")
        d=d[d.policy=="price_rule"]
        for case,g in d.groupby("case"):
            g=g.sort_values("utc_start").reset_index(drop=True)
            ix=pd.DatetimeIndex(pd.to_datetime(g.utc_start,utc=True))
            if len(g)!=7008 or not (np.diff(ix.asi8)==900*10**9).all():raise ValueError("Invalid test interval")
            info,f=solve_dispatch(g.facility_kw,g.pv_available_kw,g.price_eur_mwh,dict(CFG,grid_import_kw=limit))
            b=baseline[(baseline.case==case)&(baseline.grid_limit_kw==limit)&(baseline.policy=="price_rule")].iloc[0]
            info.update(case=case,grid_limit_kw=limit,intervals=len(g),rule_feasible=bool(b.feasible),rule_objective_eur=float(b.objective_eur) if b.feasible else None,rule_unserved_mwh=float(b.unserved_mwh))
            info["saving_vs_rule_eur"]=float(b.objective_eur-info["objective_eur"]) if b.feasible and f is not None else None
            if b.feasible and info["solver_status"]==2:raise AssertionError("Solver infeasible despite feasible rule benchmark")
            if info["optimal_within_solver_tolerance"] and b.feasible and info["saving_vs_rule_eur"] < -max(1.,abs(b.objective_eur)*.0011):raise AssertionError("Optimal benchmark worse than feasible rule")
            results.append(info)
            print(json.dumps(info,allow_nan=False),flush=True)
            if f is not None:
                f.insert(0,"utc_start",ix);f.insert(1,"case",case);f.insert(2,"grid_limit_kw",limit)
                frames.append(f)
    s=pd.DataFrame(results)
    s.to_csv(OUT/"optimization_summary.csv",index=False)
    if frames:
        full=pd.concat(frames,ignore_index=True)
        for lim,g in full.groupby("grid_limit_kw"):
            g.to_csv(OUT/f"oracle_timeseries_grid{int(lim)}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    report={"solver":"SciPy MILP / HiGHS","relative_gap_target":.001,"time_limit_seconds_per_case":90,"objective":"Import electricity cost + assumed DC discharge wear","test_window":"Identical 7008 intervals to EXP04","results":results,"limitations":["Perfect foresight of realized test prices, PV and load over the entire 73-day horizon; not a deployable or forecast-based controller.","No simultaneous charge/discharge or import/curtailment; no export; no unserved load permitted. A proven infeasible solve is distinct from a time limit without incumbent.","Time-limited incumbents are feasible schedules, not certified optima; solver lower bound and gap retained when available.","Same terminal SOC and final 24-hour charging prohibition as EXP04. No workload rescheduling, temperature feedback, capex, tariffs or calibrated battery wear.","Synthetic facility loads and PV retain prior assumptions; no claim of real-world savings."]}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False),flush=True)
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    cases=sorted(s.case.unique());x=np.arange(len(cases));labels=[c.replace("_llm","\nLLM ")+"%" for c in cases]
    fig,ax=plt.subplots(figsize=(7.09,3.3),layout="constrained")
    ref=baseline[baseline.grid_limit_kw==600]
    for i,p in enumerate(["self_consumption","price_rule"]):
        v=ref[ref.policy==p].set_index("case").loc[cases]
        ax.bar(x+(i-1)*.25,v.objective_eur/1000,.25,label=p.replace("_"," "),color=["#0072B2","#D55E00"][i])
    opt=s[s.grid_limit_kw==600].set_index("case").loc[cases]
    values=[r.get("objective_eur",np.nan) for r in opt.to_dict("records")]
    ax.bar(x+.25,np.asarray(values,dtype=float)/1000,.25,label="MILP incumbent (oracle)",color="#009E73")
    for i,r in enumerate(opt.to_dict("records")):
        if not r["incumbent_available"]:ax.text(x[i]+.25,0,"N/A",rotation=90,ha="center",va="bottom",fontsize=7)
    ax.set(xticks=x,xticklabels=labels,ylabel="73-day energy + wear cost (kEUR)")
    ax.legend(frameon=False,ncol=3,fontsize=8,loc="upper center",bbox_to_anchor=(.5,1.15));ax.grid(axis="y",alpha=.15)
    save(fig,"exp05_oracle_cost_comparison")
    fig,ax=plt.subplots(figsize=(7.09,2.9),layout="constrained")
    stress=s[s.grid_limit_kw==350].set_index("case").loc[cases]
    ax.bar(x,stress.rule_unserved_mwh,color="#D55E00",width=.5,label="Price rule")
    ymax=max(.05,float(stress.rule_unserved_mwh.max())*1.35)
    for i,r in enumerate(stress.to_dict("records")):
        label="MILP feasible" if r["incumbent_available"] else ("MILP infeasible" if r["solver_status"]==2 else "MILP unresolved")
        ax.text(x[i],float(r["rule_unserved_mwh"])+.02*ymax,label,ha="center",va="bottom",fontsize=7)
    ax.set(xticks=x,xticklabels=labels,ylabel="Unserved rule demand (MWh)",ylim=(0,ymax))
    ax.grid(axis="y",alpha=.15);save(fig,"exp05_grid_feasibility")
    if frames:
        full=pd.concat(frames,ignore_index=True)
        possible=full[full.grid_limit_kw==600]
        if len(possible):
            case="B200_llm75" if "B200_llm75" in possible.case.unique() else possible.case.iloc[0]
            w=possible[possible.case==case].iloc[:192];t=np.arange(len(w))*DT
            fig,axs=plt.subplots(3,1,figsize=(7.09,5.3),sharex=True,layout="constrained")
            axs[0].step(t,w.price_eur_mwh,where="post",color=".25");axs[0].set(ylabel="Price (EUR/MWh)",title=case.replace("_llm"," LLM ")+"% — first 48 h of test")
            axs[1].step(t,w.charge_kw,where="post",color="#009E73",label="Charge")
            axs[1].step(t,-w.discharge_kw,where="post",color="#D55E00",label="Discharge")
            axs[1].set(ylabel="AC battery power (kW)");axs[1].legend(frameon=False,ncol=2)
            axs[2].plot(np.arange(len(w)+1)*DT,np.r_[w.soc_start_kwh.iloc[0],w.soc_end_kwh],color="#0072B2")
            axs[2].set(ylabel="Stored energy (kWh)",xlabel="Elapsed test time (h)")
            for ax in axs:ax.grid(alpha=.15)
            save(fig,"exp05_oracle_dispatch")
    if not s[(s.grid_limit_kw==600)].incumbent_available.all():
        raise RuntimeError("One or more reference MILP solves have no incumbent; see partial artifacts")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
