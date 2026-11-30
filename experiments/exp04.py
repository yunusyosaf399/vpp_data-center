"""EXP04: chronological rule-based battery benchmark, no test-set tuning."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
from experiments.exp03 import pv_profile
OUT=ROOT/"results"/"exp04"
DT=.25
N_DAY=96
# 219 / 73 / 73 complete UTC days, chronological.
TRAIN=219*N_DAY
VAL=292*N_DAY
TOTAL=365*N_DAY
CFG={"pv_kwp":500.,"battery_kwh":1000.,"battery_kw":250.,"grid_import_kw":600.,"min_soc":.1,"max_soc":.9,"eta_charge":.95,"eta_discharge":.95}
WEAR=20. # EUR per MWh DC discharge; illustrative linear penalty, not calibrated ageing

def step(load,pv,price,soc,cfg,policy,low,high,terminal=False):
    """AC bus; no export, no opposing flows. Priority: service, then storage."""
    cap=cfg["battery_kwh"];lo=cap*cfg["min_soc"];hi=cap*cfg["max_soc"]
    ec=cfg["eta_charge"];ed=cfg["eta_discharge"];limit=cfg["grid_import_kw"];p=cfg["battery_kw"]
    if not (0<ec<=1 and 0<ed<=1 and 0<=lo<=hi<=cap and lo-1e-7<=soc<=hi+1e-7 and min(load,pv,p,limit)>=0):
        raise ValueError("Invalid physical parameters")
    surplus=max(pv-load,0.); deficit=max(load-pv,0.)
    charge_room=min(p,max(0.,hi-soc)/(ec*DT))
    discharge_room=min(p,max(0.,soc-lo)*ed/DT)
    charge=discharge=0.
    if policy!="pv_only":
        if terminal:
            discharge=min(deficit,discharge_room)
        elif deficit>limit or (policy=="self_consumption" and deficit>0) or (policy=="price_rule" and deficit>0 and price>=high):
            discharge=min(deficit,discharge_room)
        else:
            charge=min(surplus,charge_room)
            if policy=="price_rule" and price<=low:
                charge=min(charge_room,surplus+max(0.,limit-deficit))
    grid=min(limit,max(0.,deficit+charge-surplus-discharge))
    unmet=max(0.,deficit-discharge-limit)
    curtailed=max(0.,surplus-charge)
    new_soc=soc+DT*(ec*charge-discharge/ed)
    residual=pv+grid+discharge-(load-unmet)-charge-curtailed
    loss=DT*((1-ec)*charge+(1/ed-1)*discharge)
    return new_soc,charge,discharge,grid,curtailed,unmet,residual,loss

def run(d,cfg,policy,low=0.,high=0.,keep=False):
    if policy not in ("pv_only","self_consumption","price_rule"):
        raise ValueError("Unknown policy")
    if policy=="price_rule" and not low<high:raise ValueError("Overlapping price thresholds")
    c=dict(cfg)
    if policy=="pv_only":c.update(battery_kwh=0.,battery_kw=0.)
    load=d.facility_kw_modeled.to_numpy(float)
    price=d.price_eur_mwh.to_numpy(float)
    ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
    if len(ix)<96 or not (np.diff(ix.asi8)==900*10**9).all():raise ValueError("Invalid time grid")
    if not np.isfinite(np.column_stack([load,price])).all() or (load<0).any():raise ValueError("Invalid demand or price")
    if np.maximum(d.room_start_c,d.room_end_c).max()>27+1e-7:raise ValueError("Thermally infeasible input")
    pv=pv_profile(ix,c["pv_kwp"])
    soc=np.empty(len(ix)+1);soc[0]=c["min_soc"]*c["battery_kwh"]
    flows=np.empty((len(ix),7))
    for i in range(len(ix)):
        z=step(load[i],pv[i],price[i],soc[i],c,policy,low,high,i>=len(ix)-96)
        soc[i+1]=z[0];flows[i]=z[1:]
    ch,dis,imp,curt,unmet,res,loss=flows.T
    tol=1e-7
    if np.max(np.abs(res))>tol or np.max(np.abs(np.diff(soc)-DT*(c["eta_charge"]*ch-dis/c["eta_discharge"])))>tol:
        raise AssertionError("Interval balances")
    if (soc<c["min_soc"]*c["battery_kwh"]-tol).any() or (soc>c["max_soc"]*c["battery_kwh"]+tol).any() or (ch>c["battery_kw"]+tol).any() or (dis>c["battery_kw"]+tol).any() or (imp>c["grid_import_kw"]+tol).any() or ((ch>tol)&(dis>tol)).any():
        raise AssertionError("Physical limits")
    if abs(soc[-1]-soc[0])>tol:raise AssertionError("Unequal terminal battery inventory")
    annual_res=(pv.sum()+imp.sum()-curt.sum()-(load-unmet).sum())*DT-loss.sum()-(soc[-1]-soc[0])
    if abs(annual_res)>1e-6:raise AssertionError("Horizon energy balance")
    cost=imp*DT*price/1000
    dc_dis=dis*DT/c["eta_discharge"]/1000
    feasible=bool(unmet.max()<=tol)
    mwh=lambda a:float(np.sum(a)*DT/1000)
    s={"case":str(d.case.iloc[0]),"policy":policy,"grid_limit_kw":c["grid_import_kw"],"intervals":len(ix),"feasible":feasible,"low_eur_mwh":float(low) if policy=="price_rule" else None,"high_eur_mwh":float(high) if policy=="price_rule" else None,"demand_mwh":mwh(load),"grid_import_mwh":mwh(imp),"pv_available_mwh":mwh(pv),"curtailed_mwh":mwh(curt),"battery_charge_mwh":mwh(ch),"battery_discharge_mwh":mwh(dis),"battery_loss_mwh":float(loss.sum()/1000),"dc_discharge_mwh":float(dc_dis.sum()),"equivalent_full_cycles":float(dc_dis.sum()*1000/c["battery_kwh"]) if c["battery_kwh"] else 0.,"unserved_mwh":mwh(unmet),"unserved_intervals":int((unmet>tol).sum()),"peak_import_kw":float(imp.max()),"terminal_soc_kwh":float(soc[-1]),"max_balance_residual_kw":float(np.abs(res).max()),"horizon_balance_residual_kwh":float(annual_res),"import_cost_eur":float(cost.sum()) if feasible else None,"wear_cost_eur":float(WEAR*dc_dis.sum()) if feasible else None,"objective_eur":float(cost.sum()+WEAR*dc_dis.sum()) if feasible else None}
    if not keep:return s,None
    f=pd.DataFrame({"utc_start":ix,"case":s["case"],"policy":policy,"grid_limit_kw":c["grid_import_kw"],"facility_kw":load,"pv_available_kw":pv,"price_eur_mwh":price,"soc_start_kwh":soc[:-1],"soc_end_kwh":soc[1:],"charge_kw":ch,"discharge_kw":dis,"grid_import_kw":imp,"curtailment_kw":curt,"unserved_kw":unmet,"bus_residual_kw":res,"battery_loss_kwh":loss,"import_cost_eur":cost,"dc_discharge_mwh":dc_dis,"wear_cost_eur":WEAR*dc_dis})
    return s,f

def threshold_candidates(train_price):
    p=np.asarray(train_price,float)
    if len(p)==0 or not np.isfinite(p).all():raise ValueError("Invalid training data")
    for ql in (.1,.25,.4):
        for qh in (.6,.75,.9):
            lo,hi=np.quantile(p,[ql,qh])
            if lo<hi:yield ql,qh,float(lo),float(hi)

def save(fig,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results"/"exp02c"/"thermal_timeseries.csv.gz")
    data=data[data.thermal_scenario=="reference"]
    validation=[]; results=[]; frames=[]; selected=[]; splits=None
    for case,d in data.groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
        if len(d)!=TOTAL or not (np.diff(ix.asi8)==900*10**9).all():raise ValueError("Invalid annual data")
        train,val,test=d.iloc[:TRAIN],d.iloc[TRAIN:VAL],d.iloc[VAL:]
        split=[{"name":n,"intervals":len(g),"first_utc":str(g.utc_start.iloc[0]),"last_utc":str(g.utc_start.iloc[-1])} for n,g in [("train",train),("validation",val),("test",test)]]
        if splits is None:splits=split
        elif splits!=split:raise ValueError("Different evaluation windows")
        candidates=[]
        for ql,qh,lo,hi in threshold_candidates(train.price_eur_mwh):
            s,_=run(val,CFG,"price_rule",lo,hi)
            s.update(low_quantile=ql,high_quantile=qh)
            validation.append(s)
            if s["feasible"]:candidates.append(s)
        if not candidates:raise ValueError("No feasible validation policy")
        best=min(candidates,key=lambda s:(s["objective_eur"],s["low_quantile"],s["high_quantile"]))
        lo,hi=best["low_eur_mwh"],best["high_eur_mwh"]
        selected.append({"case":case,"low_quantile":best["low_quantile"],"high_quantile":best["high_quantile"],"low_eur_mwh":lo,"high_eur_mwh":hi,"validation_objective_eur":best["objective_eur"]})
        for limit in (600.,350.):
            for policy in ("pv_only","self_consumption","price_rule"):
                s,f=run(test,dict(CFG,grid_import_kw=limit),policy,lo,hi,True)
                results.append(s);frames.append(f)
    s=pd.DataFrame(results)
    if not s[s.grid_limit_kw==600].feasible.all():raise AssertionError("Reference service failure")
    for r in results:
        base=s[(s.case==r["case"])&(s.grid_limit_kw==r["grid_limit_kw"])&(s.policy=="self_consumption")].iloc[0]
        r["objective_saving_vs_self_consumption_eur"]=float(base.objective_eur-r["objective_eur"]) if r["feasible"] and base.feasible else None
    s=pd.DataFrame(results)
    full=pd.concat(frames,ignore_index=True)
    for lim,g in full.groupby("grid_limit_kw"):
        g.to_csv(OUT/f"test_timeseries_grid{int(lim)}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    s.to_csv(OUT/"test_summary.csv",index=False)
    pd.DataFrame(validation).to_csv(OUT/"validation_candidates.csv",index=False)
    pd.DataFrame(selected).to_csv(OUT/"selected_thresholds.csv",index=False)
    pd.DataFrame(splits).to_csv(OUT/"chronological_splits.csv",index=False)
    sensitivity=[]
    for r in results:
        if r["grid_limit_kw"]!=600 or not r["feasible"]:continue
        for wear in (0.,10.,20.,40.,80.):
            sensitivity.append({"case":r["case"],"policy":r["policy"],"wear_eur_per_dc_mwh":wear,"objective_eur":r["import_cost_eur"]+wear*r["dc_discharge_mwh"]})
    sens=pd.DataFrame(sensitivity);sens.to_csv(OUT/"wear_sensitivity.csv",index=False)
    report={"splits":splits,"config":CFG,"wear_eur_per_dc_discharge_mwh":WEAR,"selected_thresholds":selected,"test_results":results,"limitations":["Chronological held-out 73-day test, not annual or external generalization. Thresholds derived from training price quantiles and selected per workload on validation objective only.","Current interval price is assumed known from day-ahead market, no future realized prices in dispatch. Terminal last 24 h charge disabled and deficit discharged; same boundary convention for every policy.","PV and loads are measurement-informed synthetic scenarios; fixed workload and thermal demand, no scheduling control or cooling feedback.","Linear DC discharge wear penalty is an assumption, not actual degradation. Sensitivity re-scores fixed test dispatch, does not retune policies.","350 kW stress test uses thresholds selected at 600 kW and prioritizes immediate service; unserved load means infeasibility and no comparable economic objective.","No export, taxes, tariff, capex, reserve revenue or calibrated weather."]}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False),flush=True)
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    cases=sorted(s.case.unique());x=np.arange(len(cases));labels=[c.replace("_llm","\nLLM ")+"%" for c in cases]
    policies=["pv_only","self_consumption","price_rule"];colors=["#999999","#0072B2","#D55E00"]
    fig,axs=plt.subplots(1,2,figsize=(7.09,3.3),layout="constrained")
    for i,p in enumerate(policies):
        g=s[(s.grid_limit_kw==600)&(s.policy==p)].set_index("case").loc[cases]
        axs[0].bar(x+(i-1)*.25,g.import_cost_eur/1000,.25,color=colors[i],label=p.replace("_"," "))
        axs[1].bar(x+(i-1)*.25,g.objective_eur/1000,.25,color=colors[i])
    axs[0].set(ylabel="Import energy cost (kEUR)",title="(a) Energy cost")
    axs[1].set(ylabel="Energy + assumed wear (kEUR)",title="(b) Benchmark objective")
    axs[0].legend(frameon=False,fontsize=7)
    for ax in axs:ax.set_xticks(x,labels);ax.grid(axis="y",alpha=.15)
    save(fig,"exp04_heldout_cost_comparison")
    fig,axs=plt.subplots(2,1,figsize=(7.09,4.2),sharex=True,layout="constrained")
    g=full[(full.case=="B200_llm75")&(full.grid_limit_kw==600)]
    a=g[g.policy=="price_rule"].reset_index(drop=True)
    # Fixed first 48 h of held-out period, no selection by realized savings.
    t=np.arange(192)*DT
    axs[0].step(t,a.price_eur_mwh.iloc[:192],where="post",color=".25",label="Market price")
    best=next(z for z in selected if z["case"]=="B200_llm75")
    axs[0].axhline(best["low_eur_mwh"],color="#009E73",ls="--",label="Charge threshold")
    axs[0].axhline(best["high_eur_mwh"],color="#D55E00",ls="--",label="Discharge threshold")
    axs[0].set(ylabel="Price (EUR/MWh)")
    axs[0].legend(frameon=False,ncol=3,fontsize=7,loc="upper center",bbox_to_anchor=(.5,1.22))
    for p,c in zip(policies[1:],colors[1:]):
        b=g[g.policy==p].reset_index(drop=True).iloc[:192]
        axs[1].plot(t,b.soc_end_kwh,color=c,label=p.replace("_"," "),lw=1)
    axs[1].set(ylabel="Stored energy (kWh)",xlabel="Elapsed test time (h)")
    axs[1].legend(frameon=False,ncol=2,fontsize=8)
    for ax in axs:ax.grid(alpha=.15)
    save(fig,"exp04_price_thresholds_and_soc")
    fig,ax=plt.subplots(figsize=(7.09,3.1),layout="constrained")
    for i,p in enumerate(policies):
        g=s[(s.grid_limit_kw==350)&(s.policy==p)].set_index("case").loc[cases]
        ax.bar(x+(i-1)*.25,g.unserved_mwh,.25,color=colors[i],label=p.replace("_"," "))
    ax.set(xticks=x,xticklabels=labels,ylabel="Unserved test demand (MWh)")
    ax.legend(frameon=False,ncol=3,fontsize=8);ax.grid(axis="y",alpha=.15)
    save(fig,"exp04_restricted_grid_reliability")
    fig,ax=plt.subplots(figsize=(7.09,3.1),layout="constrained")
    for case in cases:
        g=sens[sens.case==case].pivot(index="wear_eur_per_dc_mwh",columns="policy",values="objective_eur")
        ax.plot(g.index,g.self_consumption-g.price_rule,marker="o",label=case.replace("_llm"," LLM ")+"%")
    ax.axhline(0,color=".5",ls="--",lw=.8)
    ax.set(xlabel="Assumed wear cost (EUR/MWh DC discharged)",ylabel="Price-rule advantage (EUR)")
    ax.legend(frameon=False,ncol=2,fontsize=8);ax.grid(alpha=.15)
    save(fig,"exp04_wear_cost_sensitivity")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
