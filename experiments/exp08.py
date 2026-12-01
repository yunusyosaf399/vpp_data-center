"""EXP08: one-factor-at-a-time sensitivity of frozen joint controller."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
from experiments.exp04 import CFG,DT,VAL
from experiments.exp07b import run
from experiments.exp02c import thermal_step
OUT=ROOT/"results/exp08"
STRESSES=[("reference",0),("battery_kwh",500),("battery_kwh",1500),("pv_kwp",250),("pv_kwp",750),("price_bias",-.2),("price_bias",.2),("it_bias",-.2),("it_bias",.2),("ambient_offset",5),("ambient_offset",10),("cop_scale",.8),("cop_scale",1.2),("grid_limit",300),("grid_limit",450)]

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results/exp02c/thermal_timeseries.csv.gz")
    results=[]
    for case,d in data[data.thermal_scenario=="reference"].groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        for limit in (350.,600.):
            # Freeze one configuration per grid regime for all perturbations.
            frac,h=(.1,2) if limit==350 else (.3,4)
            for name,value in STRESSES:
                cfg=dict(CFG,grid_import_kw=limit);g=d.copy();pb=ib=0.
                if name in ("battery_kwh","pv_kwp"):cfg[name]=value
                if name=="grid_limit":cfg["grid_import_kw"]=value
                if name=="price_bias":pb=value
                if name=="it_bias":ib=value
                if name=="ambient_offset":
                    g["ambient_synthetic_c"]+=value
                    g["cop_assumed"]=np.clip(3.5-.06*(g.ambient_synthetic_c-20),2,6)
                    # Recompute pre-test thermal state under perturbed ambient.
                    temp=24.
                    for a,p in zip(g.ambient_synthetic_c.iloc[:VAL],g.it_kw_assumed.iloc[:VAL]):
                        temp=thermal_step(temp,a,p,40.,2.,600.,24.)[0]
                    g.loc[VAL,"room_start_c"]=temp
                if name=="cop_scale":g["cop_assumed"]*=value
                s,f=run(g,cfg,frac,int(h/DT),forecast_price_bias=pb,forecast_it_bias=ib)
                s.update(case=case,reference_grid_kw=limit,actual_grid_kw=cfg["grid_import_kw"],stress=name,value=value,flex_fraction=frac,deadline_hours=h,battery_kwh=cfg["battery_kwh"],pv_kwp=cfg["pv_kwp"])
                results.append(s);print(json.dumps(s,allow_nan=False),flush=True)
                f.to_csv(OUT/f"ts_{case}_{int(limit)}_{name}_{value}.csv.gz",index=False,compression="gzip")
    s=pd.DataFrame(results);s.to_csv(OUT/"sensitivity_summary.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps({"results":results,"limitations":["One-factor-at-a-time deterministic stress tests, not a probabilistic uncertainty analysis.","Forecast bias applies to historical persistence predictions except current observed interval; realized demand and prices unchanged.","Battery power remains fixed when energy capacity changes; PV remains deterministic.","Grid-regime policy settings selected from earlier reused test data; not independent validation.","No capex or investment sizing conclusions."]},indent=2,allow_nan=False))
    plt.rcParams.update({"font.size":8,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False})
    labels=[f"{n} {v:g}" for n,v in STRESSES]
    for metric,label in [("unserved_mwh","Unserved energy (MWh)"),("objective_eur","Feasible cost (EUR)"),("max_room_c","Maximum room temperature (C)"),("max_overdue_kwh","Maximum overdue work (kWh)")]:
        fig,axs=plt.subplots(2,2,figsize=(7.09,7),layout="constrained")
        for ax,(case,g) in zip(axs.flat,s.groupby("case")):
            for lim in (350.,600.):
                z=g[g.reference_grid_kw==lim]
                ax.plot(z[metric].to_numpy(),np.arange(len(labels)),marker="o",label=f"{lim:g} kW reference")
            ax.set(yticks=np.arange(len(labels)),yticklabels=labels,title=case,xlabel=label);ax.invert_yaxis();ax.grid(alpha=.2)
        axs.flat[0].legend(frameon=False,fontsize=7)
        for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
            kw={"dpi":dpi} if dpi else {}
            if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
            fig.savefig(OUT/f"exp08_{metric}.{ext}",**kw)
        plt.close(fig)
if __name__=="__main__":main()
