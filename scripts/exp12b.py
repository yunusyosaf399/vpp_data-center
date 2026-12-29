"""EXP12B: matched LP/MILP pilot, original physical execution unchanged."""
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.sparse import hstack,vstack,lil_matrix
import scripts.exp11b as base
original=base.linprog
stats=[]
def mode_solver(obj, A_ub,b_ub,A_eq,b_eq,bounds,method):
    n=len(obj)//10; nv=len(obj); j=np.arange(n)
    C,D,G,K=[j+i*n for i in (1,2,3,4)]
    z=nv+j;y=nv+n+j
    extra=lil_matrix((4*n,nv+2*n));rhs=np.zeros(4*n)
    for i in j:
        c,d,g,k=[bounds[v[i]][1] for v in (C,D,G,K)]
        extra[i,C[i]]=1;extra[i,z[i]]=-c
        extra[n+i,D[i]]=1;extra[n+i,z[i]]=d;rhs[n+i]=d
        extra[2*n+i,G[i]]=1;extra[2*n+i,y[i]]=-g
        extra[3*n+i,K[i]]=1;extra[3*n+i,y[i]]=k;rhs[3*n+i]=k
    pad=lambda a:hstack([a,lil_matrix((a.shape[0],2*n))],format="csr")
    mat=vstack([pad(A_eq),pad(A_ub),extra.tocsr()],format="csc")
    lo=np.r_[b_eq,np.full(len(b_ub)+4*n,-np.inf)]
    hi=np.r_[b_eq,b_ub,rhs]
    start=time.perf_counter()
    ans=milp(np.r_[obj,np.zeros(2*n)],integrality=np.r_[np.zeros(nv),np.ones(2*n)],bounds=Bounds([b[0] for b in bounds]+[0]*2*n,[np.inf if b[1] is None else b[1] for b in bounds]+[1]*2*n),constraints=LinearConstraint(mat,lo,hi),options={"time_limit":10.,"mip_rel_gap":1e-4})
    gap=getattr(ans,"mip_gap",None)
    stats.append(dict(status=int(ans.status),seconds=time.perf_counter()-start,gap=float(gap) if gap is not None and np.isfinite(gap) else None))
    # No LP substitution; original evaluator uses its explicit fallback.
    if ans.success:
        overlap_b=float(np.max(np.minimum(ans.x[C],ans.x[D])))
        overlap_g=float(np.max(np.minimum(ans.x[G],ans.x[K])))
        stats[-1].update(overlap_battery_kw=overlap_b,overlap_grid_kw=overlap_g)
        if max(overlap_b,overlap_g)>base.EPS:
            stats[-1]["status"]=4
            stats[-1]["rejected_mode_violation"]=True
            print("Rejected MILP plan",overlap_b,overlap_g,flush=True)
            ans.success=False;ans.status=4
        else:
            ans.x=ans.x[:nv]
    return ans
def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--days",type=int,choices=[2,28,73],default=2);p.add_argument("--case-index",type=int,default=0);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    m=json.loads((a.archive/"manifest.json").read_text());name="exp02c/thermal_timeseries.csv.gz";f=a.archive/name
    assert hashlib.sha256(f.read_bytes()).hexdigest()==next(r["sha256"] for r in m["files"] if r["path"]==name)
    d=pd.read_csv(f);d=d[d.thermal_scenario=="reference"];series={}
    for case,g in d.groupby("case"):
        g=g.sort_values("utc_start");ix=pd.DatetimeIndex(pd.to_datetime(g.utc_start,utc=True))
        assert len(ix)==35040 and (np.diff(ix.asi8)==900*10**9).all()
        series[case]=dict(ix=ix,it=g.it_kw_assumed.to_numpy(float),pv=base.pv_profile(ix,base.CFG["pv_kwp"]),price=g.price_eur_mwh.to_numpy(float),ambient=g.ambient_synthetic_c.to_numpy(float),cop=g.cop_assumed.to_numpy(float),room=g.room_start_c.to_numpy(float),facility=g.facility_kw_modeled.to_numpy(float),days=ix.tz_convert("Europe/Berlin").strftime("%Y-%m-%d").to_numpy())
    cap=float(np.ceil(1.1*max(s["it"][:base.TRAIN].max() for s in series.values())/10)*10);assert cap==440
    case=sorted(series)[a.case_index];s=series[case];rows=[]
    for lim in (350.,600.):
        for frac,h in base.FLEX:
            for pol in ("day_cost","day_ramp_high"):
                for solver in ("LP","MILP"):
                    stats.clear();base.linprog=original if solver=="LP" else mode_solver
                    r,frame=base.evaluate(s,base.VAL,base.VAL+a.days*96,dict(base.CFG,grid_import_kw=lim),cap,frac,h,base.POLICIES[pol])
                    r.update(case=case,grid_limit_kw=lim,flex_fraction=frac,deadline_hours=h,policy=pol,solver=solver,days=a.days,solver_status_counts={str(k):sum(x["status"]==k for x in stats) for k in sorted({x["status"] for x in stats})},max_reported_mip_gap=max((x["gap"] for x in stats if x["gap"] is not None),default=None))
                    r["rejected_mode_plans"]=sum(x.get("rejected_mode_violation",False) for x in stats)
                    r["max_grid_overlap_kw"]=max((x.get("overlap_grid_kw",0.) for x in stats),default=0.)
                    r["max_battery_overlap_kw"]=max((x.get("overlap_battery_kw",0.) for x in stats),default=0.)
                    rows.append(r);frame.to_csv(a.out/f"{int(lim)}_{frac}_{pol}_{solver}.csv.gz",index=False,compression="gzip")
                    (a.out/"summary.json").write_text(json.dumps(rows,indent=2,allow_nan=False));print(case,lim,frac,pol,solver,r["feasible"],flush=True)
    assert len(rows)==24
    pairs=[]
    for l,r in zip(rows[::2],rows[1::2]):
        valid=l["feasible"] and r["feasible"]
        pairs.append(dict(case=case,grid_limit_kw=l["grid_limit_kw"],flex_fraction=l["flex_fraction"],policy=l["policy"],lp_feasible=l["feasible"],milp_feasible=r["feasible"],cost_delta_eur=r["objective_eur"]-l["objective_eur"] if valid else None,ramp_delta_kw_h=r["p95_abs_ramp_kw_h"]-l["p95_abs_ramp_kw_h"] if valid else None,shortage_delta_mwh=r["unserved_mwh"]-l["unserved_mwh"],milp_fallback_intervals=r["fallback_intervals"]))
    pd.DataFrame(pairs).to_csv(a.out/"pairs.csv",index=False)
if __name__=="__main__":main()
