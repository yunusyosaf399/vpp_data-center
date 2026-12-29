import argparse,json,hashlib
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
m=json.loads((a.archive/"manifest.json").read_text())
s=json.loads((a.archive/"summary.json").read_text());selected=s["selected_policy"]
records=[]
for r in m["files"]:
    if not (r["path"].startswith("test_") and r["path"].endswith(".csv.gz")):continue
    f=a.archive/r["path"];assert hashlib.sha256(f.read_bytes()).hexdigest()==r["sha256"]
    d=pd.read_csv(f);d["utc_start"]=pd.to_datetime(d.utc_start,utc=True)
    for frac in (.1,.3):
        q=d[(d.flex_fraction==frac)&d.policy.isin(["day_cost",selected])].copy()
        # Predefined first 48 hours, no outcome-based selection.
        q=q[q.utc_start<q.utc_start.min()+pd.Timedelta(hours=48)]
        assert len(q)==384
        fig,ax=plt.subplots(7,1,figsize=(10,12),sharex=True,layout="constrained")
        for pol,g in q.groupby("policy"):
            g=g.sort_values("utc_start");x=(g.utc_start-g.utc_start.min()).dt.total_seconds()/3600
            ax[0].plot(x,g.price_eur_mwh,label=pol)
            ax[1].plot(x,g.scheduled_it_kw,label=pol)
            ax[2].plot(x,g.charge_kw-g.discharge_kw,label=pol)
            ax[3].plot(x,g.soc_end_kwh,label=pol)
            ax[4].plot(x,g.grid_import_kw,label=pol)
            ax[5].plot(x,g.backlog_kwh,label=pol)
            ax[6].plot(x,g.unserved_kw,label=pol)
            records.append(dict(case=str(g.case.iloc[0]),grid_kw=float(g.grid_limit_kw.iloc[0]),flex=frac,policy=pol,window_cost_eur=float((g.import_cost_eur+g.wear_cost_eur).sum()),window_shortage_kwh=float(g.unserved_kw.sum()*.25),window_max_overdue_kwh=float(g.overdue_kwh.max())))
        ax[1].plot(x,g.original_it_kw,ls="--",color="black",label="original IT")
        ax[4].axhline(g.grid_limit_kw.iloc[0],ls=":",color="black")
        for b,y in zip(ax,["Price (EUR/MWh)","IT (kW)","Battery net charge (kW)","SOC (kWh)","Grid import (kW)","Backlog (kWh)","Shortage (kW)"]):b.set_ylabel(y);b.grid(alpha=.2)
        ax[0].legend();ax[1].legend();ax[-1].set_xlabel("Hours from test start (UTC)")
        name=f.stem.replace(".csv","")+f"_flex{int(frac*100)}"
        fig.savefig(a.out/(name+".png"),dpi=600);fig.savefig(a.out/(name+".pdf"));plt.close(fig)
pd.DataFrame(records).to_csv(a.out/"window_metrics.csv",index=False)
assert len(records)==32
