"""EXP10c: sparse full-horizon perfect-foresight LP bound and MILP incumbent."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix
from experiments.exp01 import ROOT
from experiments.exp04 import CFG,DT,VAL,WEAR
from experiments.exp03 import pv_profile
OUT=ROOT/"results/exp10c"

def solve(d,cfg,frac,deadline,integer):
    it=d.it_kw_assumed.to_numpy()[VAL:];n=len(it)
    price=d.price_eur_mwh.to_numpy()[VAL:];cop=d.cop_assumed.to_numpy()[VAL:];amb=d.ambient_synthetic_c.to_numpy()[VAL:]
    ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True));pv=pv_profile(ix,cfg["pv_kwp"])[VAL:]
    cap=np.maximum(float(d.it_kw_assumed.iloc[:VAL].max()),it)
    mandatory=it*(1-frac);arr=it*frac*DT;available=np.cumsum(arr)
    # x=executed flexible energy, b=cumulative execution, c/d=AC battery flows,
    # g=grid, k=curtailment, q=thermal cooling, e=SOC, t=temperature, z=battery mode.
    x,b,c,ds,g,k,q,e,t,z=[np.arange(n)+j*n for j in range(10)]
    m=10*n;lo=np.zeros(m);hi=np.full(m,np.inf);obj=np.zeros(m)
    soc0=cfg["min_soc"]*cfg["battery_kwh"];p=cfg["battery_kw"]
    hi[x]=(cap-mandatory)*DT;hi[b]=available
    lo[b]=np.r_[np.zeros(deadline),available[:n-deadline]] if deadline else available.copy()
    lo[b[-1]]=available[-1];hi[c]=p;hi[ds]=p;hi[g]=cfg["grid_import_kw"];hi[k]=pv;hi[q]=600
    lo[e]=soc0;hi[e]=cfg["max_soc"]*cfg["battery_kwh"];hi[e[-1]]=soc0
    hi[c[-96:]]=0;lo[t]=-np.inf;hi[t]=27;hi[z]=1
    obj[g]=price*DT/1000;obj[ds]=WEAR*DT/cfg["eta_discharge"]/1000
    rr=[];cc=[];vv=[];lb=[];ub=[]
    def row(terms,l,u):
        j=len(lb);lb.append(l);ub.append(u)
        for col,val in terms:rr.append(j);cc.append(col);vv.append(val)
    a=np.exp(-2*DT/40);h=1-a;temp0=float(d.room_start_c.iloc[VAL])
    for i in range(n):
        row([(b[i],1),(x[i],-1)]+([(b[i-1],-1)] if i else []),0,0)
        rhs=1.05*mandatory[i]-pv[i]
        row([(g[i],1),(ds[i],1),(c[i],-1),(k[i],-1),(x[i],-1.05/DT),(q[i],-1/cop[i])],rhs,rhs)
        rhs=0 if i else soc0
        row([(e[i],1),(c[i],-DT*cfg["eta_charge"]),(ds[i],DT/cfg["eta_discharge"])]+([(e[i-1],-1)] if i else []),rhs,rhs)
        rhs=h*(amb[i]+mandatory[i]/2)+(0 if i else a*temp0)
        row([(t[i],1),(x[i],-h/(2*DT)),(q[i],h/2)]+([(t[i-1],-a)] if i else []),rhs,rhs)
        row([(c[i],1),(z[i],-p)],-np.inf,0)
        row([(ds[i],1),(z[i],p)],-np.inf,p)
    A=coo_matrix((vv,(rr,cc)),shape=(len(lb),m)).tocsc()
    integ=np.zeros(m,dtype=int)
    if integer:integ[z]=1
    ans=milp(obj,integrality=integ,bounds=Bounds(lo,hi),constraints=LinearConstraint(A,lb,ub),options={"time_limit":90.,"mip_rel_gap":.005})
    valid=False;res=None
    if ans.x is not None:
        v=ans.x;av=A@v
        res=float(max(0,np.max(np.asarray(lb)-av),np.max(av-np.asarray(ub)),np.max(lo-v),np.max(v-hi)))
        valid=res<1e-5 and (not integer or np.max(np.abs(v[z]-np.round(v[z])))<1e-5)
    finite=lambda v:float(v) if v is not None and np.isfinite(v) else None
    return dict(status=int(ans.status),message=str(ans.message),objective_eur=finite(ans.fun) if valid else None,valid_incumbent=bool(valid),max_constraint_violation=res,dual_bound_eur=finite(getattr(ans,"mip_dual_bound",None)),mip_gap=finite(getattr(ans,"mip_gap",None)))

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results/exp02c/thermal_timeseries.csv.gz")
    causal=pd.read_csv(ROOT/"results/exp07b/joint_summary.csv");rows=[]
    for case,d in data[data.thermal_scenario=="reference"].groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        for lim in (350.,600.):
            frac,h=(.1,2) if lim==350 else (.3,4)
            cfg=dict(CFG,grid_import_kw=lim)
            lp=solve(d,cfg,frac,int(h/DT),False);mi=solve(d,cfg,frac,int(h/DT),True)
            old=causal[(causal.case==case)&(causal.grid_limit_kw==lim)&(causal.flex_fraction==frac)&(causal.deadline_hours==h)].iloc[0]
            bound=lp["objective_eur"] if lp["status"]==0 else None
            if bound is not None and bool(old.feasible):assert bound<=old.objective_eur+1e-4
            rows.append(dict(case=case,grid_limit_kw=lim,flex_fraction=frac,deadline_hours=h,lp_lower_bound_eur=bound,lp=lp,milp=mi,causal_objective_eur=float(old.objective_eur) if bool(old.feasible) else None,causal_feasible=bool(old.feasible)))
            print(json.dumps(rows[-1],allow_nan=False),flush=True)
    (OUT/"summary.json").write_text(json.dumps({"results":rows,"limitations":["Full 73-day perfect foresight, same workload arrival/deadline/capacity and battery terminal restrictions.","Thermal dynamics exact linear RC but cooling dispatch optimized up to 27 C rather than causal 24 C thermostat; expanded feasible set, not identical-policy comparison.","LP relaxes battery mode; only optimal LP is a certified model lower bound within solver tolerance.","MILP incumbent is not a certified optimum unless solver gap supports it; no unserved energy permitted.","Synthetic fluid workload and thermal inputs; retrospective configurations."]},indent=2,allow_nan=False))
    a=pd.json_normalize(rows);a.to_csv(OUT/"benchmark.csv",index=False)
    fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    j=np.arange(len(a))
    for offset,col,label in [(-.25,"lp_lower_bound_eur","LP bound"),(0,"milp.objective_eur","MILP incumbent"),(.25,"causal_objective_eur","Causal")]:
        ax.bar(j+offset,a[col].astype(float)/1000,.24,label=label)
    ax.set(xticks=j,xticklabels=[f"{c} / {l:g}" for c,l in zip(a.case,a.grid_limit_kw)],ylabel="Objective (kEUR)");ax.tick_params(axis="x",labelrotation=45);ax.legend(frameon=False)
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"exp10c_benchmark.{ext}",**kw)
    plt.close(fig)
if __name__=="__main__":main()
