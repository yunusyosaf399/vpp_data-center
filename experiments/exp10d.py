"""EXP10d: grid-facing metrics from matched joint-controller trajectories."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
from experiments.exp04 import CFG,DT,VAL
from experiments.exp03 import pv_profile
OUT=ROOT/"results/exp10d"
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results/exp02c/thermal_timeseries.csv.gz")
    summary=pd.read_csv(ROOT/"results/exp07b/joint_summary.csv")
    rows=[]
    for (case,lim),group in summary.groupby(["case","grid_limit_kw"]):
        d=data[(data.case==case)&(data.thermal_scenario=="reference")].sort_values("utc_start")
        ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
        pv=pv_profile(ix,CFG["pv_kwp"])[VAL:]
        ts=pd.read_csv(ROOT/f"results/exp07b/timeseries_{case}_{int(lim)}.csv.gz")
        for _,s in group.iterrows():
            f=ts[(ts.flex_fraction==s.flex_fraction)&(ts.deadline_hours==s.deadline_hours)]
            assert len(f)==len(pv) and np.array_equal(pd.to_datetime(f.utc_start,utc=True).astype("int64").to_numpy(),ix[VAL:].asi8)
            g=f.grid_import_kw.to_numpy();r=np.diff(g)/DT
            delta=f.scheduled_it_kw.to_numpy()-f.original_it_kw.to_numpy()
            curt=f.curtailment_kw.to_numpy()
            assert np.all(curt>=-1e-6) and np.all(curt<=pv+1e-6)
            rows.append(dict(case=case,grid_limit_kw=float(lim),flex_fraction=float(s.flex_fraction),deadline_hours=float(s.deadline_hours),feasible=bool(s.feasible),peak_grid_kw=float(g.max()),p95_grid_kw=float(np.percentile(g,95)),mean_grid_kw=float(g.mean()),grid_import_mwh=float(g.sum()*DT/1000),ramp_abs_p95_kw_h=float(np.percentile(abs(r),95)),ramp_abs_max_kw_h=float(abs(r).max()),ramp_up_max_kw_h=float(max(0,r.max())),ramp_down_max_kw_h=float(max(0,-r.min())),near_limit_intervals=int((g>=.99*lim).sum()),pv_available_mwh=float(pv.sum()*DT/1000),pv_curtailed_mwh=float(curt.sum()*DT/1000),pv_utilization_fraction=float(1-curt.sum()/pv.sum()),battery_efc=float(f.discharge_kw.sum()*DT/CFG["eta_discharge"]/CFG["battery_kwh"]),shifted_it_mwh=float(np.maximum(-delta,0).sum()*DT/1000),recovered_it_mwh=float(np.maximum(delta,0).sum()*DT/1000),max_backlog_kwh=float(f.backlog_kwh.max()),unserved_mwh=float(s.unserved_mwh)))
    a=pd.DataFrame(rows);assert len(a)==48
    a.to_csv(OUT/"grid_metrics.csv",index=False)
    metrics=["peak_grid_kw","p95_grid_kw","ramp_abs_p95_kw_h","pv_curtailed_mwh","battery_efc","grid_import_mwh"]
    pairs=[]
    for (case,lim),g in a.groupby(["case","grid_limit_kw"]):
        base=g[g.flex_fraction==0].iloc[0]
        for _,v in g[g.flex_fraction>0].iterrows():
            pair=dict(case=case,grid_limit_kw=float(lim),flex_fraction=float(v.flex_fraction),deadline_hours=float(v.deadline_hours),both_feasible=bool(base.feasible and v.feasible))
            for k in metrics:pair[k+"_delta"]=float(v[k]-base[k]) if pair["both_feasible"] else None
            pairs.append(pair)
    pd.DataFrame(pairs).to_csv(OUT/"paired_grid_metrics.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps({"results":rows,"paired":pairs,"limitations":["Same-run EXP07b trajectories, no new independent data.","Paired benefits reported only when both fixed and flexible scenarios are feasible.","PV utilization is noncurtailed PV fraction, not proof of renewable provenance of battery discharge.","Ramps are 15-minute average changes expressed in kW/h; no subinterval or frequency response claims.","No network power flow, ancillary service market or grid emissions modeled.","Shifted IT energy is a fluid proxy, not delivered compute during shortages."]},indent=2,allow_nan=False))
    for k in ["peak_grid_kw","ramp_abs_p95_kw_h","pv_utilization_fraction","battery_efc"]:
        fig,axs=plt.subplots(2,2,figsize=(7,5),layout="constrained")
        for ax,(case,g) in zip(axs.flat,a[a.grid_limit_kw==600].groupby("case")):
            j=np.arange(len(g));ax.bar(j,g[k],color=["#4477aa" if v else "#bbbbbb" for v in g.feasible]);ax.set(title=case,ylabel=k.replace("_"," "),xticks=j,xticklabels=[f"{f:.0%}/{h:g}h" for f,h in zip(g.flex_fraction,g.deadline_hours)]);ax.tick_params(axis="x",labelrotation=35)
        for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
            kw={"dpi":dpi} if dpi else {}
            if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
            fig.savefig(OUT/f"exp10d_{k}.{ext}",**kw)
        plt.close(fig)
if __name__=="__main__":main()
