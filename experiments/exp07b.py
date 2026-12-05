"""EXP07b: causal rolling joint LP with FIFO deadline guard and exact thermal replay."""
import json
from collections import deque
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import linprog
from experiments.exp01 import ROOT
from experiments.exp02c import thermal_step
from experiments.exp03 import pv_profile
from experiments.exp04 import CFG,DT,WEAR,VAL
from experiments.exp05b import project
OUT=ROOT/"results/exp07b"

def plan(arr,mandatory,pv,price,factor,cap,soc,cfg,queue,deadline,terminal):
    n=len(arr); t=np.arange(n); X=t; C=n+t; D=2*n+t; G=3*n+t; K=4*n+t; U=5*n+t; E=6*n+np.arange(n+1); m=7*n+1
    # E has n+1 elements; final index is 7*n.
    lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"];p=cfg["battery_kw"]
    eq=np.zeros((2*n,m));rhs=np.r_[mandatory*factor-pv,np.zeros(n)]
    for i in t:
        eq[i,[X[i],C[i],D[i],G[i],K[i],U[i]]]=[-factor[i]/DT,-1,1,1,-1,1]
        eq[n+i,[E[i+1],E[i],C[i],D[i]]]=[1,-1,-DT*cfg["eta_charge"],DT/cfg["eta_discharge"]]
    pending=sum(v for _,v in queue)
    available=pending+np.cumsum(arr)
    due=np.array([sum(v for d,v in queue if d<=i)+arr[:max(0,i-deadline+1)].sum() for i in t])
    if terminal:due[-1]=available[-1]
    a=np.zeros((2*n,m));b=np.r_[available,-due]
    for i in t:a[i,X[:i+1]]=1;a[n+i,X[:i+1]]=-1
    bounds=[(0,max(0.,(cap[i]-mandatory[i])*DT)) for i in t]+[(0,p)]*n+[(0,p)]*n+[(0,cfg["grid_import_kw"])]*n+[(0,float(v)) for v in pv]+[(0,None)]*n+[(soc,soc)]+[(lo,hi)]*n
    if terminal:bounds[-1]=(lo,lo)
    obj=np.zeros(m);obj[G]=price*DT/1000;obj[D]=WEAR*DT/cfg["eta_discharge"]/1000;obj[U]=1000*DT;obj[C]=1e-5;obj[X]=-1e-6
    ans=linprog(obj,A_ub=a,b_ub=b,A_eq=eq,b_eq=rhs,bounds=bounds,method="highs")
    return None if not ans.success else np.column_stack([ans.x[X],ans.x[C],ans.x[D]])

def run(d,cfg,frac,deadline,forecast_price_bias=0.,forecast_it_bias=0.,start_index=VAL,capacity_ceiling=None,it_lag=672):
    it=d.it_kw_assumed.to_numpy();price=d.price_eur_mwh.to_numpy();ambient=d.ambient_synthetic_c.to_numpy();cop=d.cop_assumed.to_numpy()
    ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True));pv=pv_profile(ix,cfg["pv_kwp"]);n=len(it)-start_index
    cap=float(it[:start_index].max()) if capacity_ceiling is None else float(capacity_ceiling);soc=cfg["min_soc"]*cfg["battery_kwh"];initial=soc;temp=float(d.room_start_c.iloc[start_index]);q=deque();rows=[];fallback=0
    for k in range(n):
        i=start_index+k
        if k%4==0:
            h=min(32,n-k); a=it[i-it_lag:i-it_lag+h].copy();a*=1+forecast_it_bias;a[0]=it[i]
            b=price[i-96:i-96+h].copy();b*=1+forecast_price_bias;b[0]=price[i]
            # Forecast thermal electrical multiplier, exact thermal replay below.
            fac=1.05+1/cop[i-96:i-96+h].copy();fac[0]=1.05+1/cop[i]
            pending=[(max(0,due-k),v) for due,v in q]
            z=plan(a*frac*DT,a*(1-frac),pv[i:i+h],b,fac,np.maximum(cap,a),soc,cfg,pending,deadline,k+h==n)
        j=k%4
        arrival=it[i]*frac*DT
        if arrival>0:q.append((min(n-1,k+deadline),arrival))
        backlog=sum(v for _,v in q);due=sum(v for t,v in q if t<=k)
        mandatory=it[i]*(1-frac);room=(max(cap,it[i])-mandatory)*DT
        # Guard: never defer current arrivals if doing so would exceed
        # available current execution capacity for already due work.
        request=arrival if z is None else z[j,0]
        if z is None:fallback+=1
        # Clear backlog proactively using spare capacity in final deadline window.
        if k>=n-deadline-1:request=room
        execute=min(backlog,room,max(due,request))
        left=execute
        while q and left>1e-9:
            t,v=q.popleft();take=min(v,left);left-=take
            if v-take>1e-9:q.appendleft((t,v-take))
        overdue=sum(v for t,v in q if t<=k);backlog=sum(v for _,v in q)
        power=mandatory+execute/DT
        end,cool,_,_,terr=thermal_step(temp,ambient[i],power,40.,2.,600.,24.)
        load=1.05*power+cool/cop[i]
        ch,dis=(0.,0.) if z is None else z[j,1:]
        nxt,c,ds,g,curt,u,res,loss=project(load,pv[i],soc,cfg,ch,dis,k>=n-96)
        rows.append([it[i],power,arrival,execute,backlog,overdue,temp,end,load,soc,nxt,c,ds,g,curt,u,res,terr,loss,g*DT*price[i]/1000,WEAR*ds*DT/cfg["eta_discharge"]/1000])
        temp=end;soc=nxt
    f=pd.DataFrame(rows,columns="original_it_kw scheduled_it_kw arrival_kwh executed_kwh backlog_kwh overdue_kwh room_start_c room_end_c facility_kw soc_start_kwh soc_end_kwh charge_kw discharge_kw grid_import_kw curtailment_kw unserved_kw bus_residual_kw thermal_residual_kwh battery_loss_kwh import_cost_eur wear_cost_eur".split())
    residual=float((f.original_it_kw-f.scheduled_it_kw).sum()*DT-f.backlog_kwh.iloc[-1])
    if max(abs(residual),f.bus_residual_kw.abs().max(),f.thermal_residual_kwh.abs().max())>1e-5:raise AssertionError("Balance")
    if f.grid_import_kw.max()>cfg["grid_import_kw"]+1e-6 or f.soc_end_kwh.min()<initial-1e-6 or f.soc_end_kwh.max()>cfg["max_soc"]*cfg["battery_kwh"]+1e-6:raise AssertionError("Bounds")
    feasible=bool(f.unserved_kw.max()<1e-6 and f.overdue_kwh.max()<1e-6 and f.backlog_kwh.iloc[-1]<1e-6 and abs(soc-initial)<1e-6 and f[["room_start_c","room_end_c"]].max().max()<=27+1e-6)
    s=dict(feasible=feasible,objective_eur=float(f.import_cost_eur.sum()+f.wear_cost_eur.sum()) if feasible else None,unserved_mwh=float(f.unserved_kw.sum()*DT/1000),max_overdue_kwh=float(f.overdue_kwh.max()),terminal_backlog_kwh=float(f.backlog_kwh.iloc[-1]),terminal_soc_kwh=float(soc),workload_residual_kwh=residual,peak_grid_kw=float(f.grid_import_kw.max()),max_room_c=float(f[["room_start_c","room_end_c"]].max().max()),fallback_intervals=fallback)
    f.insert(0,"utc_start",ix[start_index:]);return s,f

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results/exp02c/thermal_timeseries.csv.gz")
    old=pd.read_csv(ROOT/"results/exp07/flex_summary.csv")
    results=[]
    for case,d in data[data.thermal_scenario=="reference"].groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        for lim in (350.,600.):
            frames=[]
            for frac,h in [(0.,1),(.1,2),(.2,1),(.2,4),(.3,1),(.3,4)]:
                s,f=run(d,dict(CFG,grid_import_kw=lim),frac,int(h/DT))
                s.update(case=case,grid_limit_kw=lim,flex_fraction=frac,deadline_hours=h)
                b=old[(old.case==case)&(old.grid_limit_kw==lim)&(old.flex_fraction==frac)&(old.deadline_hours==h)].iloc[0]
                s.update(heuristic_feasible=bool(b.feasible),heuristic_objective_eur=float(b.objective_eur) if b.feasible else None,heuristic_unserved_mwh=float(b.unserved_mwh),heuristic_overdue_kwh=float(b.max_overdue_kwh))
                results.append(s);print(json.dumps(s,allow_nan=False),flush=True)
                f["flex_fraction"]=frac;f["deadline_hours"]=h;frames.append(f)
            pd.concat(frames).to_csv(OUT/f"timeseries_{case}_{int(lim)}.csv.gz",index=False,compression="gzip")
    s=pd.DataFrame(results);s.to_csv(OUT/"joint_summary.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps({"results":results,"limitations":["Rolling 8-hour LP, hourly replanning, previous-week IT and previous-day price forecasts, current observations at replanning; deterministic PV.","Relaxed LP may request opposing flows; physical projection enforces actual battery dispatch. Not a certified joint MILP optimum.","Approximate forecast cooling multiplier; exact RC replay with realized ambient and COP.","FIFO fluid workload proxy, illustrative capacity ceiling, no measured job traces.","Selected subset of EXP07 scenarios, reused test period, exploratory comparison."]},indent=2,allow_nan=False))
    plt.rcParams.update({"font.size":9,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False})
    for metric,base,label in [("unserved_mwh","heuristic_unserved_mwh","Unserved energy (MWh)"),("max_overdue_kwh","heuristic_overdue_kwh","Overdue workload (kWh)"),("objective_eur","heuristic_objective_eur","Feasible cost (EUR)")]:
        fig,axs=plt.subplots(2,2,figsize=(7.09,5),layout="constrained")
        for ax,(case,g) in zip(axs.flat,s[s.grid_limit_kw==350].groupby("case")):
            x=np.arange(len(g));ax.bar(x-.18,g[base],.36,label="Heuristic");ax.bar(x+.18,g[metric],.36,label="Joint LP")
            ax.set(xticks=x,xticklabels=[f"{a*100:.0f}%/{h}h" for a,h in zip(g.flex_fraction,g.deadline_hours)],title=case,ylabel=label);ax.tick_params(axis="x",labelrotation=35);ax.grid(axis="y",alpha=.2)
        axs.flat[0].legend(frameon=False)
        for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
            kw={"dpi":dpi} if dpi else {}
            if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
            fig.savefig(OUT/f"exp07b_{metric}.{ext}",**kw)
        plt.close(fig)
if __name__=="__main__":main()
