"""EXP07: causal FIFO workload deferral with thermal feedback and frozen battery rule."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from collections import deque
from experiments.exp01 import ROOT
from experiments.exp02c import thermal_step
from experiments.exp03 import pv_profile
from experiments.exp04 import CFG, DT, WEAR, VAL, step
OUT=ROOT/"results"/"exp07"

def schedule(it, price, pv, ambient, cop, cfg, fraction, deadline, low, high, initial_temp, capacity):
    n=len(it); q=deque(); backlog=0.; temp=initial_temp
    soc=cfg["min_soc"]*cfg["battery_kwh"]; initial_soc=soc
    rows=[]; tol=1e-6
    for i in range(n):
        arrival=it[i]*fraction*DT
        if arrival>0:
            q.append([min(i+deadline,n-1),arrival]); backlog+=arrival
        mandatory=it[i]*(1-fraction)
        due=sum(v for d,v in q if d<=i)
        # Capacity is an assumed IT power ceiling, frozen from pre-test history.
        # Always allow original instantaneous demand to avoid artificial baseline clipping.
        ceiling=max(capacity,it[i])
        room=max(0.,(ceiling-mandatory)*DT)
        # Reserve enough capacity for due work; record any missed deadlines.
        # Current-price/PV heuristic, no future realized observations.
        target=room if price[i]<=low or pv[i]>mandatory*1.35 else 0.
        if price[i]<high:
            target=max(target,min(room,max(0.,(cfg["grid_import_kw"]+pv[i])/1.35-mandatory)*DT))
        execute=min(backlog,room,max(due,target))
        left=execute
        while q and left>1e-10:
            take=min(left,q[0][1]);q[0][1]-=take;left-=take
            if q[0][1]<1e-10:q.popleft()
        backlog-=execute
        overdue=sum(v for d,v in q if d<=i)
        power=mandatory+execute/DT
        end,cool,_,_,terr=thermal_step(temp,ambient[i],power,40.,2.,600.,24.)
        facility=1.05*power+cool/cop[i]
        z=step(facility,pv[i],price[i],soc,cfg,"price_rule",low,high,i>=n-96)
        nxt,ch,dis,imp,curt,unmet,res,loss=z
        rows.append([it[i],power,arrival,execute,backlog,overdue,temp,end,cool/cop[i],facility,soc,nxt,ch,dis,imp,curt,unmet,res,terr,loss,imp*DT*price[i]/1000,WEAR*dis*DT/cfg["eta_discharge"]/1000])
        temp=end;soc=nxt
    f=pd.DataFrame(rows,columns="original_it_kw scheduled_it_kw arrival_kwh executed_kwh backlog_kwh overdue_kwh room_start_c room_end_c cooling_kw facility_kw soc_start_kwh soc_end_kwh charge_kw discharge_kw grid_import_kw curtailment_kw unserved_kw bus_residual_kw thermal_residual_kwh battery_loss_kwh import_cost_eur wear_cost_eur".split())
    conservation=float((f.original_it_kw-f.scheduled_it_kw).sum()*DT-f.backlog_kwh.iloc[-1])
    if abs(conservation)>tol or f.bus_residual_kw.abs().max()>tol or f.thermal_residual_kwh.abs().max()>tol:raise AssertionError("Conservation")
    if f.grid_import_kw.max()>cfg["grid_import_kw"]+tol or f.soc_end_kwh.min()<initial_soc-tol or f.soc_end_kwh.max()>cfg["max_soc"]*cfg["battery_kwh"]+tol:raise AssertionError("Physical bounds")
    feasible=bool(f.unserved_kw.max()<tol and f.overdue_kwh.max()<tol and abs(backlog)<tol and abs(soc-initial_soc)<tol and f[["room_start_c","room_end_c"]].max().max()<=27+tol)
    s=dict(feasible=feasible,objective_eur=float(f.import_cost_eur.sum()+f.wear_cost_eur.sum()) if feasible else None,unserved_mwh=float(f.unserved_kw.sum()*DT/1000),peak_grid_kw=float(f.grid_import_kw.max()),peak_facility_kw=float(f.facility_kw.max()),max_room_c=float(f[["room_start_c","room_end_c"]].max().max()),max_overdue_kwh=float(f.overdue_kwh.max()),terminal_backlog_kwh=float(backlog),terminal_soc_kwh=float(soc),workload_residual_kwh=conservation,facility_mwh=float(f.facility_kw.sum()*DT/1000),max_backlog_kwh=float(f.backlog_kwh.max()))
    return s,f

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results/exp02c/thermal_timeseries.csv.gz")
    thresholds=pd.read_csv(ROOT/"results/exp04/selected_thresholds.csv").set_index("case")
    results=[]; frames=[]
    for case,d in data[data.thermal_scenario=="reference"].groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        capacity=float(d.it_kw_assumed.iloc[:VAL].max())
        d=d.iloc[VAL:].reset_index(drop=True)
        ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
        pv=pv_profile(ix,CFG["pv_kwp"])
        low,high=thresholds.loc[case,["low_eur_mwh","high_eur_mwh"]]
        for limit in (350.,600.):
            for frac,h in [(0.,1)]+[(a,b) for a in (.1,.2,.3) for b in (1,2,4)]:
                s,f=schedule(d.it_kw_assumed.to_numpy(),d.price_eur_mwh.to_numpy(),pv,d.ambient_synthetic_c.to_numpy(),d.cop_assumed.to_numpy(),dict(CFG,grid_import_kw=limit),frac,int(h/DT),low,high,float(d.room_start_c.iloc[0]),capacity)
                s.update(case=case,grid_limit_kw=limit,flex_fraction=frac,deadline_hours=h)
                results.append(s);print(json.dumps(s,allow_nan=False),flush=True)
                f.insert(0,"utc_start",ix);f["case"]=case;f["grid_limit_kw"]=limit;f["flex_fraction"]=frac;f["deadline_hours"]=h
                frames.append(f)
    summary=pd.DataFrame(results);summary.to_csv(OUT/"flex_summary.csv",index=False)
    full=pd.concat(frames,ignore_index=True)
    for (case,lim),g in full.groupby(["case","grid_limit_kw"]):
        g.to_csv(OUT/f"timeseries_{case}_{int(lim)}.csv.gz",index=False,compression="gzip")
    (OUT/"summary.json").write_text(json.dumps({"results":results,"limitations":["Divisible IT energy proxy, not measured job traces or latency.","Causal FIFO heuristic with frozen price thresholds, not joint optimal dispatch.","IT ceiling is pre-test maximum or current original demand, whichever is greater; illustrative capacity assumption.","Missed deadlines, unserved power or thermal violations invalidate economic comparisons.","Reused test period is exploratory, not independent confirmation."]},indent=2,allow_nan=False))
    plt.rcParams.update({"font.size":9,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False})
    for metric,label in [("unserved_mwh","Unserved energy (MWh)"),("objective_eur","Feasible objective (EUR)"),("max_overdue_kwh","Maximum overdue work (kWh)")]:
        fig,axs=plt.subplots(2,2,figsize=(7.09,5),layout="constrained")
        for ax,(case,g) in zip(axs.flat,summary[summary.grid_limit_kw==350].groupby("case")):
            for h in (1,2,4):
                z=g[(g.deadline_hours==h)|(g.flex_fraction==0)].sort_values("flex_fraction")
                ax.plot(z.flex_fraction*100,z[metric],marker="o",label=f"{h} h")
            ax.set(title=case,xlabel="Flexible IT fraction (%)",ylabel=label);ax.grid(alpha=.2)
        axs.flat[0].legend(frameon=False)
        for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
            kw={"dpi":dpi} if dpi else {}
            if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
            fig.savefig(OUT/f"exp07_{metric}.{ext}",**kw)
        plt.close(fig)
if __name__=="__main__":
    main()
