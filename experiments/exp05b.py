"""EXP05b: forecast-limited receding-horizon battery dispatch."""
import json
import time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
from experiments.exp03 import pv_profile
from experiments.exp04 import CFG,DT,WEAR,VAL,TOTAL,step as rule_step
from experiments.exp05 import solve_dispatch
OUT=ROOT/"results"/"exp05b"
HORIZON=96
REPLAN=24

def forecast(load,price,i,h):
    """At i, only earlier history and current measurements are available."""
    if i<672 or not 1<=h<=96 or i+h>len(load):raise ValueError("Invalid forecast window")
    a=np.array(load[i-672:i-672+h],dtype=float,copy=True)
    b=np.array(price[i-96:i-96+h],dtype=float,copy=True)
    a[0]=load[i];b[0]=price[i]
    return a,b

def project(load,pv,soc,cfg,ch_request,dis_request,terminal=False):
    cap=cfg["battery_kwh"];lo=cfg["min_soc"]*cap;hi=cfg["max_soc"]*cap
    ec=cfg["eta_charge"];ed=cfg["eta_discharge"];p=cfg["battery_kw"];limit=cfg["grid_import_kw"]
    surplus=max(pv-load,0.);deficit=max(load-pv,0.)
    cmax=min(p,max(0.,hi-soc)/(ec*DT),surplus+max(0.,limit-deficit))
    dmax=min(p,max(0.,soc-lo)*ed/DT,deficit)
    if terminal:ch,dis=0.,dmax
    elif deficit>limit:
        ch=0.;dis=min(dmax,max(deficit-limit,dis_request,0.))
    elif dis_request>1e-7 and deficit>0:
        ch=0.;dis=min(dmax,max(0.,dis_request))
    else:
        ch=min(cmax,max(0.,ch_request));dis=0.
    imp=min(limit,max(0.,deficit+ch-surplus-dis))
    unmet=max(0.,deficit-dis-limit)
    curt=max(0.,surplus-ch)
    nxt=soc+DT*(ec*ch-dis/ed)
    residual=pv+imp+dis-(load-unmet)-ch-curt
    loss=DT*((1-ec)*ch+(1/ed-1)*dis)
    return nxt,ch,dis,imp,curt,unmet,residual,loss

def run(d,cfg,low,high):
    ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
    if len(ix)!=TOTAL or not (np.diff(ix.asi8)==900*10**9).all():raise ValueError("Invalid time grid")
    load=d.facility_kw_modeled.to_numpy(float);price=d.price_eur_mwh.to_numpy(float)
    if not np.isfinite(np.column_stack([load,price])).all() or (load<0).any():raise ValueError("Invalid input")
    if np.maximum(d.room_start_c,d.room_end_c).max()>27+1e-7:raise ValueError("Thermal input infeasible")
    pv=pv_profile(ix,cfg["pv_kwp"])
    n=TOTAL-VAL;lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"]
    soc=np.empty(n+1);soc[0]=lo;flows=np.empty((n,7))
    requests=np.zeros((n,2));fallback=np.zeros(n,dtype=bool);plans=[]
    for k in range(0,n,REPLAN):
        i=VAL+k;h=min(HORIZON,n-k);count=min(REPLAN,n-k)
        if k>=n-96:
            f=None;status="terminal"
        else:
            a,b=forecast(load,price,i,h)
            terminal=max(0,k+h-(n-96))
            start=time.perf_counter()
            info,f=solve_dispatch(a,pv[i:i+h],b,cfg,terminal_intervals=terminal,time_limit=1.,initial_soc=soc[k])
            elapsed=time.perf_counter()-start
            status=str(info["solver_status"])
            plans.append({"utc_start":str(ix[i]),"case":str(d.case.iloc[0]),"grid_limit_kw":cfg["grid_import_kw"],"solver_status":info["solver_status"],"incumbent_available":info["incumbent_available"],"relative_mip_gap":info["relative_mip_gap"],"solve_seconds":elapsed,"load_forecast_mae_kw_excluding_current":float(np.abs(a[1:]-load[i+1:i+h]).mean()) if h>1 else 0.,"price_forecast_mae_eur_mwh_excluding_current":float(np.abs(b[1:]-price[i+1:i+h]).mean()) if h>1 else 0.})
        for j in range(count):
            pos=k+j;actual=i+j;terminal=pos>=n-96
            if f is None:
                z=rule_step(load[actual],pv[actual],price[actual],soc[pos],cfg,"price_rule",low,high,terminal)
                fallback[pos]=not terminal
                requests[pos]=[z[1],z[2]]
            else:
                requests[pos]=[max(0.,float(f.charge_kw.iloc[j])),max(0.,float(f.discharge_kw.iloc[j]))]
                z=project(load[actual],pv[actual],soc[pos],cfg,*requests[pos],terminal)
            soc[pos+1]=z[0];flows[pos]=z[1:]
    ch,dis,imp,curt,unmet,res,loss=flows.T
    ec=cfg["eta_charge"];ed=cfg["eta_discharge"];tol=1e-6
    if np.max(np.abs(res))>tol or np.max(np.abs(np.diff(soc)-DT*(ec*ch-dis/ed)))>tol:raise AssertionError("Interval balances")
    if (soc<lo-tol).any() or (soc>hi+tol).any() or (imp>cfg["grid_import_kw"]+tol).any() or (ch>cfg["battery_kw"]+tol).any() or (dis>cfg["battery_kw"]+tol).any() or ((ch>tol)&(dis>tol)).any() or ((imp>tol)&(curt>tol)).any():raise AssertionError("Physical limits")
    l=load[VAL:];v=pv[VAL:];p=price[VAL:]
    annual_res=(v.sum()+imp.sum()-curt.sum()-(l-unmet).sum())*DT-loss.sum()-(soc[-1]-soc[0])
    if abs(annual_res)>1e-6:raise AssertionError("Horizon energy balance")
    terminal_ok=bool(abs(soc[-1]-soc[0])<=tol)
    feasible=bool(unmet.max()<=tol and terminal_ok)
    cost=imp*DT*p/1000;wear=WEAR*dis*DT/ed/1000
    s={"case":str(d.case.iloc[0]),"grid_limit_kw":cfg["grid_import_kw"],"intervals":n,"feasible":feasible,"terminal_soc_equal":terminal_ok,"terminal_soc_kwh":float(soc[-1]),"unserved_mwh":float(unmet.sum()*DT/1000),"unserved_intervals":int((unmet>tol).sum()),"objective_eur":float(cost.sum()+wear.sum()) if feasible else None,"import_cost_eur":float(cost.sum()) if feasible else None,"wear_cost_eur":float(wear.sum()) if feasible else None,"peak_import_kw":float(imp.max()),"grid_import_mwh":float(imp.sum()*DT/1000),"equivalent_full_cycles":float(dis.sum()*DT/ed/cfg["battery_kwh"]),"curtailed_mwh":float(curt.sum()*DT/1000),"battery_loss_mwh":float(loss.sum()/1000),"fallback_intervals":int(fallback.sum()),"plan_count":len(plans),"plans_with_incumbent":sum(int(q["incumbent_available"]) for q in plans),"mean_solve_seconds":float(np.mean([q["solve_seconds"] for q in plans])),"max_bus_residual_kw":float(np.abs(res).max()),"horizon_balance_residual_kwh":float(annual_res)}
    f=pd.DataFrame({"utc_start":ix[VAL:],"case":s["case"],"grid_limit_kw":cfg["grid_import_kw"],"facility_kw":l,"pv_available_kw":v,"price_eur_mwh":p,"requested_charge_kw":requests[:,0],"requested_discharge_kw":requests[:,1],"charge_kw":ch,"discharge_kw":dis,"soc_start_kwh":soc[:-1],"soc_end_kwh":soc[1:],"grid_import_kw":imp,"curtailment_kw":curt,"unserved_kw":unmet,"bus_residual_kw":res,"battery_loss_kwh":loss,"import_cost_eur":cost,"wear_cost_eur":wear,"fallback":fallback})
    return s,f,plans

def save(fig,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    thermal=pd.read_csv(ROOT/"results"/"exp02c"/"thermal_timeseries.csv.gz")
    thermal=thermal[thermal.thermal_scenario=="reference"]
    base=pd.read_csv(ROOT/"results"/"exp04"/"test_summary.csv")
    thresholds=pd.read_csv(ROOT/"results"/"exp04"/"selected_thresholds.csv").set_index("case")
    oracle=pd.read_csv(ROOT/"results"/"exp05"/"optimization_summary.csv")
    results=[];frames=[];plans=[]
    for case,d in thermal.groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        low,high=thresholds.loc[case,["low_eur_mwh","high_eur_mwh"]]
        for lim in (600.,350.):
            s,f,p=run(d,dict(CFG,grid_import_kw=lim),low,high)
            b=base[(base.case==case)&(base.grid_limit_kw==lim)&(base.policy=="price_rule")].iloc[0]
            o=oracle[(oracle.case==case)&(oracle.grid_limit_kw==lim)].iloc[0]
            s["rule_objective_eur"]=float(b.objective_eur) if b.feasible else None
            s["oracle_objective_eur"]=float(o.objective_eur) if o.incumbent_available else None
            s["rule_unserved_mwh"]=float(b.unserved_mwh)
            s["saving_vs_rule_eur"]=float(b.objective_eur-s["objective_eur"]) if s["feasible"] and b.feasible else None
            s["gap_above_oracle_eur"]=float(s["objective_eur"]-o.objective_eur) if s["feasible"] and o.incumbent_available else None
            if s["feasible"] and o.incumbent_available and s["objective_eur"]<float(o.dual_bound_eur)-.01:raise AssertionError("MPC cost below oracle lower bound")
            results.append(s);frames.append(f);plans.extend(p)
            print(json.dumps(s,allow_nan=False),flush=True)
    summary=pd.DataFrame(results);full=pd.concat(frames,ignore_index=True)
    summary.to_csv(OUT/"mpc_summary.csv",index=False);pd.DataFrame(plans).to_csv(OUT/"forecast_solver_log.csv",index=False)
    for lim,g in full.groupby("grid_limit_kw"):
        g.to_csv(OUT/f"mpc_timeseries_grid{int(lim)}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    report={"forecast_horizon_intervals":HORIZON,"replan_intervals":REPLAN,"solver_time_limit_seconds":1.,"results":results,"limitations":["Historical persistence forecasts: previous week load, previous day price, current observations at plan start; deterministic synthetic PV known in advance. No future realized load or price passed to solver. Forecast error logged retrospectively, not fed to policy.","Replan every six hours over 24-hour horizon, target minimum SOC at end of each forecast horizon; use feasible incumbent or frozen EXP04 price rule if none. Apply physical action projection to realized current demand.","Final 24 h charge disabled and discharge into demand. Terminal inventory failure or unserved energy excludes cost comparisons.","Forecast-limited controller uses more information than EXP04 but less than the full-horizon oracle. Same test period, hardware and wear objective; no test-set tuning of horizon or forecast parameters.","Fixed synthetic facility demand, PV, thermal and wear assumptions; no workload scheduling or calibrated weather. Not a field-validated controller."]}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    cases=sorted(summary.case.unique());x=np.arange(len(cases));labels=[c.replace("_llm","\nLLM ")+"%" for c in cases]
    v=summary[summary.grid_limit_kw==600].set_index("case").loc[cases]
    fig,ax=plt.subplots(figsize=(7.09,3.2),layout="constrained")
    for i,(col,label,color) in enumerate([("rule_objective_eur","Price rule","#D55E00"),("objective_eur","Forecast-limited MPC","#0072B2"),("oracle_objective_eur","Perfect-foresight oracle","#009E73")]):
        ax.bar(x+(i-1)*.25,pd.to_numeric(v[col],errors="coerce")/1000,.25,label=label,color=color)
    ax.set(xticks=x,xticklabels=labels,ylabel="73-day energy + wear cost (kEUR)")
    ax.legend(frameon=False,ncol=3,fontsize=7,loc="upper center",bbox_to_anchor=(.5,1.16));ax.grid(axis="y",alpha=.15);save(fig,"exp05b_cost_comparison")
    v=summary[summary.grid_limit_kw==350].set_index("case").loc[cases]
    fig,ax=plt.subplots(figsize=(7.09,2.8),layout="constrained")
    ax.bar(x-.18,v.rule_unserved_mwh,.36,label="Price rule",color="#D55E00")
    ax.bar(x+.18,v.unserved_mwh,.36,label="MPC",color="#0072B2")
    ax.set(xticks=x,xticklabels=labels,ylabel="Unserved test demand (MWh)")
    ax.legend(frameon=False);ax.grid(axis="y",alpha=.15);save(fig,"exp05b_grid_reliability")
    g=full[(full.case=="B200_llm75")&(full.grid_limit_kw==350)].iloc[:192]
    t=np.arange(len(g))*DT
    fig,axs=plt.subplots(3,1,figsize=(7.09,5.2),sharex=True,layout="constrained")
    axs[0].step(t,g.price_eur_mwh,where="post",color=".25");axs[0].set(ylabel="Price (EUR/MWh)")
    axs[1].step(t,g.grid_import_kw,where="post",color="#0072B2",label="Grid import")
    axs[1].axhline(350,color=".5",ls="--",label="Grid limit");axs[1].set(ylabel="Power (kW)");axs[1].legend(frameon=False,ncol=2)
    axs[2].plot(np.arange(len(g)+1)*DT,np.r_[g.soc_start_kwh.iloc[0],g.soc_end_kwh],color="#009E73")
    axs[2].set(ylabel="Stored energy (kWh)",xlabel="Elapsed test time (h)")
    for a in axs:a.grid(alpha=.15)
    save(fig,"exp05b_mpc_dispatch")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
