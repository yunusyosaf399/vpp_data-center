import argparse,json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import scripts.exp11b as b

def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--case-index",type=int,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    name="exp02c/thermal_timeseries.csv.gz";f=a.archive/name;m=json.loads((a.archive/"manifest.json").read_text());assert hashlib.sha256(f.read_bytes()).hexdigest()==next(r["sha256"] for r in m["files"] if r["path"]==name)
    d=pd.read_csv(f);d=d[d.thermal_scenario=="reference"];case=sorted(d.case.unique())[a.case_index];g=d[d.case==case].sort_values("utc_start");ix=pd.DatetimeIndex(pd.to_datetime(g.utc_start,utc=True));assert len(ix)==35040
    s=dict(ix=ix,it=g.it_kw_assumed.to_numpy(float),pv=b.pv_profile(ix,b.CFG["pv_kwp"]),price=g.price_eur_mwh.to_numpy(float),ambient=g.ambient_synthetic_c.to_numpy(float),cop=g.cop_assumed.to_numpy(float),room=g.room_start_c.to_numpy(float),facility=g.facility_kw_modeled.to_numpy(float),days=ix.tz_convert("Europe/Berlin").strftime("%Y-%m-%d").to_numpy())
    original=b.plan;rows=[]
    # Deterministic bias stress, not a calibrated probabilistic forecast model.
    scenarios={"reference":(1.,1.),"it_under_10":(.9,1.),"it_over_10":(1.1,1.),"pv_under_20":(1.,.8),"pv_over_20":(1.,1.2),"joint_adverse":(.9,1.2)}
    for lim in (350.,600.):
        for frac,h in b.FLEX[1:]:
            for pol in ("day_cost","day_ramp_high"):
                for label,(it_scale,pv_scale) in scenarios.items():
                    def stressed(it,pv,price,ambient,cop,*args):
                        it=it.copy();pv=pv.copy();it[1:]*=it_scale;pv[1:]*=pv_scale
                        return original(it,pv,price,ambient,cop,*args)
                    b.plan=stressed
                    try:r,_=b.evaluate(s,b.VAL,b.VAL+28*96,dict(b.CFG,grid_import_kw=lim),440.,frac,h,b.POLICIES[pol])
                    finally:b.plan=original
                    r.update(case=case,grid_limit_kw=lim,flex_fraction=frac,policy=pol,stress=label,it_scale=it_scale,pv_scale=pv_scale)
                    rows.append(r);pd.json_normalize(rows).to_csv(a.out/"stress.csv",index=False);print(case,lim,frac,pol,label,r["feasible"],flush=True)
    assert len(rows)==48
    d=pd.DataFrame(rows);keys=["grid_limit_kw","flex_fraction","policy"];ref=d[d.stress=="reference"].set_index(keys);pairs=[]
    for r in d.itertuples():
        if r.stress=="reference":continue
        q=ref.loc[(r.grid_limit_kw,r.flex_fraction,r.policy)];ok=bool(q.feasible and r.feasible)
        pairs.append(dict(case=case,grid_limit_kw=r.grid_limit_kw,flex_fraction=r.flex_fraction,policy=r.policy,stress=r.stress,both_feasible=ok,reference_feasible=bool(q.feasible),stress_feasible=bool(r.feasible),cost_delta_eur=r.objective_eur-q.objective_eur if ok else None,ramp_delta_kw_h=r.p95_abs_ramp_kw_h-q.p95_abs_ramp_kw_h,shortage_delta_mwh=r.unserved_mwh-q.unserved_mwh))
    pd.DataFrame(pairs).to_csv(a.out/"pairs.csv",index=False)
if __name__=="__main__":main()
