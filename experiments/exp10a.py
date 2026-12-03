"""EXP10a independent residual audit of joint controller time series."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
from experiments.exp04 import CFG,DT,VAL,WEAR
from experiments.exp03 import pv_profile
OUT=ROOT/"results/exp10a"
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results/exp02c/thermal_timeseries.csv.gz")
    summary=pd.read_csv(ROOT/"results/exp07b/joint_summary.csv")
    rows=[]
    for (case,lim),group in summary.groupby(["case","grid_limit_kw"]):
        d=data[(data.case==case)&(data.thermal_scenario=="reference")].sort_values("utc_start").reset_index(drop=True)
        ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
        pv=pv_profile(ix,CFG["pv_kwp"])[VAL:]
        price=d.price_eur_mwh.to_numpy()[VAL:]
        ts=pd.read_csv(ROOT/f"results/exp07b/timeseries_{case}_{int(lim)}.csv.gz")
        for _,s in group.iterrows():
            f=ts[(ts.flex_fraction==s.flex_fraction)&(ts.deadline_hours==s.deadline_hours)].reset_index(drop=True)
            assert len(f)==len(pv) and np.array_equal(pd.to_datetime(f.utc_start,utc=True).astype("int64").to_numpy(),ix[VAL:].asi8)
            assert np.isfinite(f.select_dtypes("number")).all().all()
            c=f.charge_kw.to_numpy();dis=f.discharge_kw.to_numpy();g=f.grid_import_kw.to_numpy();u=f.unserved_kw.to_numpy();k=f.curtailment_kw.to_numpy()
            start=f.soc_start_kwh.to_numpy();end=f.soc_end_kwh.to_numpy()
            ec=CFG["eta_charge"];ed=CFG["eta_discharge"];lo=CFG["min_soc"]*CFG["battery_kwh"];hi=CFG["max_soc"]*CFG["battery_kwh"]
            bus=pv+g+dis-f.facility_kw.to_numpy()+u-c-k
            soc=end-start-DT*(ec*c-dis/ed)
            queue=np.cumsum(f.arrival_kwh-f.executed_kwh)-f.backlog_kwh
            work=(f.original_it_kw*(1-s.flex_fraction)+f.executed_kwh/DT)-f.scheduled_it_kw
            cost=float(np.sum(g*DT*price/1000+WEAR*dis*DT/ed/1000))
            maxabs=lambda x:float(np.max(np.abs(x)))
            r=dict(case=case,grid_limit_kw=float(lim),flex_fraction=float(s.flex_fraction),deadline_hours=float(s.deadline_hours),bus_residual_kw=maxabs(bus),soc_residual_kwh=maxabs(soc),soc_continuity_kwh=maxabs(start[1:]-end[:-1]),queue_residual_kwh=maxabs(queue),workload_residual_kw=maxabs(work),thermal_residual_kwh=maxabs(f.thermal_residual_kwh),unserved_mwh=float(u.sum()*DT/1000),shortage_intervals=int((u>1e-6).sum()),terminal_soc_error_kwh=float(max(abs(start[0]-lo),abs(end[-1]-lo))),cost_error_eur=abs(cost-s.objective_eur) if bool(s.feasible) else None)
            assert max(r[x] for x in ["bus_residual_kw","soc_residual_kwh","soc_continuity_kwh","queue_residual_kwh","workload_residual_kw","thermal_residual_kwh","terminal_soc_error_kwh"])<1e-5,r
            assert min(c.min(),dis.min(),g.min(),u.min(),k.min())>=-1e-6
            assert max(c.max(),dis.max())<=CFG["battery_kw"]+1e-6 and g.max()<=lim+1e-6
            assert start.min()>=lo-1e-6 and end.min()>=lo-1e-6 and start.max()<=hi+1e-6 and end.max()<=hi+1e-6
            assert not ((c>1e-6)&(dis>1e-6)).any()
            assert abs(r["unserved_mwh"]-s.unserved_mwh)<1e-7
            feasible=bool(u.max()<1e-6 and f.overdue_kwh.max()<1e-6 and f.backlog_kwh.iloc[-1]<1e-6 and r["terminal_soc_error_kwh"]<1e-6 and f[["room_start_c","room_end_c"]].max().max()<=27+1e-6)
            assert feasible==bool(s.feasible)
            if feasible:assert r["cost_error_eur"]<1e-5
            r["feasible"]=feasible;rows.append(r)
    assert len(rows)==48
    a=pd.DataFrame(rows);a.to_csv(OUT/"audit.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps({"results":rows,"limitations":["Independent algebraic recomputation from same-run joint-controller time series, not independent data validation.","Thermal residual is recorded by original solver, not independently recomputed here.","Queue conservation does not independently prove individual job deadlines; fluid workload proxy.","Shortage intervals invalidate service delivery; thermal and workload results conditional on requested power.","Causal forecast and terminal policy reviewed in source, not proven by this residual audit."]},indent=2,allow_nan=False))
    cols=["bus_residual_kw","soc_residual_kwh","queue_residual_kwh","workload_residual_kw","thermal_residual_kwh"]
    fig,ax=plt.subplots(figsize=(7,3.5),layout="constrained")
    ax.barh(cols,[max(1e-16,a[x].max()) for x in cols]);ax.set_xscale("log");ax.axvline(1e-5,color="black",linestyle="--",label="Audit tolerance");ax.set_xlabel("Maximum absolute residual (native units)");ax.legend()
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"exp10a_residuals.{ext}",**kw)
    plt.close(fig)
if __name__=="__main__":main()
