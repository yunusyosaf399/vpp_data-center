import argparse,json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import scripts.exp11b as b

def analyze(p,out):
    d=pd.DataFrame(json.loads((p/"summary.json").read_text()))
    assert len(d)==96
    keys=["case","grid_limit_kw","flex_fraction","policy"]
    l=d[d.solver=="LP"].set_index(keys);m=d[d.solver=="MILP"].set_index(keys)
    assert l.index.is_unique and m.index.is_unique and set(l.index)==set(m.index)
    m=m.reindex(l.index);ok=l.feasible&m.feasible
    report={"matched":len(l),"joint_feasible":int(ok.sum()),"lp_feasible":int(l.feasible.sum()),"milp_feasible":int(m.feasible.sum()),"rejected_mode_plans":int(m.rejected_mode_plans.sum()),"max_grid_overlap_kw":float(m.max_grid_overlap_kw.max()),"max_battery_overlap_kw":float(m.max_battery_overlap_kw.max()),"lp_fallback_intervals":int(l.fallback_intervals.sum()),"milp_fallback_intervals":int(m.fallback_intervals.sum()),"lp_mean_solver_seconds":float(l.mean_solver_seconds.mean()),"milp_mean_solver_seconds":float(m.mean_solver_seconds.mean()),"joint_cost_delta_eur":float((m.loc[ok,"objective_eur"]-l.loc[ok,"objective_eur"]).sum()),"joint_mean_ramp_delta_kw_h":float((m.loc[ok,"p95_abs_ramp_kw_h"]-l.loc[ok,"p95_abs_ramp_kw_h"]).mean()) if ok.any() else None}
    (out/"pilot_analysis.json").write_text(json.dumps(report,indent=2,allow_nan=False));print(json.dumps(report),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--pilot",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--case-index",type=int,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    analyze(a.pilot,a.out)
    name="exp02c/thermal_timeseries.csv.gz";f=a.archive/name;m=json.loads((a.archive/"manifest.json").read_text());assert hashlib.sha256(f.read_bytes()).hexdigest()==next(r["sha256"] for r in m["files"] if r["path"]==name)
    d=pd.read_csv(f);d=d[d.thermal_scenario=="reference"];case=sorted(d.case.unique())[a.case_index];g=d[d.case==case].sort_values("utc_start");ix=pd.DatetimeIndex(pd.to_datetime(g.utc_start,utc=True));assert len(ix)==35040
    s=dict(ix=ix,it=g.it_kw_assumed.to_numpy(float),pv=b.pv_profile(ix,b.CFG["pv_kwp"]),price=g.price_eur_mwh.to_numpy(float),ambient=g.ambient_synthetic_c.to_numpy(float),cop=g.cop_assumed.to_numpy(float),room=g.room_start_c.to_numpy(float),facility=g.facility_kw_modeled.to_numpy(float),days=ix.tz_convert("Europe/Berlin").strftime("%Y-%m-%d").to_numpy())
    rows=[]
    for lim in (350.,600.):
        for frac,h in b.FLEX:
            for alpha in (0.,.005,.02,.05,.1):
                r,_=b.evaluate(s,b.VAL,b.VAL+28*96,dict(b.CFG,grid_import_kw=lim),440.,frac,h,dict(b.POLICIES["day_cost"],ramp=alpha))
                r.update(case=case,grid_limit_kw=lim,flex_fraction=frac,deadline_hours=h,alpha=alpha)
                rows.append(r);print(case,lim,frac,alpha,r["feasible"],flush=True)
                pd.json_normalize(rows).to_csv(a.out/"sensitivity.csv",index=False)
    assert len(rows)==30
    d=pd.DataFrame(rows)
    fig,ax=plt.subplots(2,3,figsize=(10,6),layout="constrained")
    for i,lim in enumerate((350.,600.)):
        for j,(frac,h) in enumerate(b.FLEX):
            q=d[(d.grid_limit_kw==lim)&(d.flex_fraction==frac)];q=q[q.feasible]
            z=ax[i,j];z.scatter(q.p95_abs_ramp_kw_h,q.objective_eur)
            for r in q.itertuples():z.annotate(str(r.alpha),(r.p95_abs_ramp_kw_h,r.objective_eur),fontsize=7)
            z.set(title=f"{lim:g} kW / {frac:.0%} flexible ({len(q)}/5 feasible)",xlabel="P95 ramp (kW/h)",ylabel="Cost (EUR)");z.grid(alpha=.2)
    fig.savefig(a.out/"sensitivity.png",dpi=600);fig.savefig(a.out/"sensitivity.pdf")
if __name__=="__main__":main()
