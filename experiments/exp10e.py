"""EXP10e: deterministic compound stress, matched fixed/flexible controllers."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
from experiments.exp04 import CFG,DT,VAL
from experiments.exp07b import run
from experiments.exp02c import thermal_step
OUT=ROOT/"results/exp10e"
# name, PV scale, ambient offset C, COP scale, grid scale, price forecast bias, IT forecast bias
STRESSES=[("reference",1,0,1,1,0,0),("forecast_under",1,0,1,1,-.2,-.2),("forecast_over",1,0,1,1,.2,.2),("hot_low_pv",.5,10,.8,1,0,0),("grid_forecast",1,0,1,.85,.2,-.2),("compound_severe",.5,10,.8,.85,.2,-.2)]
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results/exp02c/thermal_timeseries.csv.gz")
    rows=[]
    for case,d in data[data.thermal_scenario=="reference"].groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        for limit in (350.,600.):
            for name,pv,heat,cop,grid,pb,ib in STRESSES:
                cfg=dict(CFG,grid_import_kw=limit*grid,pv_kwp=CFG["pv_kwp"]*pv)
                g=d.copy();g["ambient_synthetic_c"]+=heat
                g["cop_assumed"]=np.clip(3.5-.06*(g.ambient_synthetic_c-20),2,6)*cop
                temp=24.
                for a,p in zip(g.ambient_synthetic_c.iloc[:VAL],g.it_kw_assumed.iloc[:VAL]):
                    temp=thermal_step(temp,a,p,40.,2.,600.,24.)[0]
                g.loc[VAL,"room_start_c"]=temp
                for frac,h in [(0.,1),(.1,2) if limit==350 else (.3,4)]:
                    s,f=run(g,cfg,frac,int(h/DT),forecast_price_bias=pb,forecast_it_bias=ib)
                    s.update(case=case,reference_grid_kw=limit,actual_grid_kw=cfg["grid_import_kw"],stress=name,flex_fraction=frac,deadline_hours=h,pv_scale=pv,ambient_offset_c=heat,cop_scale=cop,price_bias=pb,it_bias=ib,shortage_intervals=int((f.unserved_kw>1e-6).sum()),peak_unserved_kw=float(f.unserved_kw.max()))
                    rows.append(s);print(json.dumps(s,allow_nan=False),flush=True)
                    # Preserve compact per-interval evidence, split by scenario.
                    f.to_csv(OUT/f"ts_{case}_{int(limit)}_{name}_{frac}.csv.gz",index=False,compression="gzip")
    a=pd.DataFrame(rows);assert len(a)==96
    a.to_csv(OUT/"compound_summary.csv",index=False)
    pairs=[]
    for (case,lim,stress),g in a.groupby(["case","reference_grid_kw","stress"]):
        b=g[g.flex_fraction==0].iloc[0];v=g[g.flex_fraction>0].iloc[0]
        both=bool(b.feasible and v.feasible)
        pairs.append(dict(case=case,reference_grid_kw=float(lim),stress=stress,both_feasible=both,fixed_feasible=bool(b.feasible),flex_feasible=bool(v.feasible),cost_delta_eur=float(v.objective_eur-b.objective_eur) if both else None,unserved_delta_mwh=float(v.unserved_mwh-b.unserved_mwh)))
    pd.DataFrame(pairs).to_csv(OUT/"paired_compound.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps({"results":rows,"paired":pairs,"limitations":["Deterministic compound scenarios, not probability estimates or confidence intervals.","Forecast biases change predictions, not realized market prices or IT arrivals.","PV scaling changes deterministic available generation, not stochastic cloud errors.","Fixed policy configurations selected retrospectively on original test period; no retuning under stress.","Temperature and scheduled work conditional on requested power; shortage invalidates service delivery.","Cost comparison only when both controllers feasible."]},indent=2,allow_nan=False))
    for metric,label in [("unserved_mwh","Unserved energy (MWh)"),("objective_eur","Feasible objective (EUR)")]:
        fig,axs=plt.subplots(2,2,figsize=(7,6),layout="constrained")
        for ax,(case,g) in zip(axs.flat,a.groupby("case")):
            for lim in (350.,600.):
                for flexible in (False,True):
                    z=g[(g.reference_grid_kw==lim)&((g.flex_fraction>0)==flexible)].set_index("stress").reindex([x[0] for x in STRESSES])
                    ax.plot(np.arange(len(z)),z[metric],marker="o",linestyle="-" if flexible else "--",label=f"{lim:g} kW "+("flex" if flexible else "fixed"))
            ax.set(title=case,ylabel=label,xticks=np.arange(len(STRESSES)),xticklabels=[x[0].replace("_"," ") for x in STRESSES]);ax.tick_params(axis="x",labelrotation=45)
        axs.flat[0].legend(fontsize=7,frameon=False)
        for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
            kw={"dpi":dpi} if dpi else {}
            if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
            fig.savefig(OUT/f"exp10e_{metric}.{ext}",**kw)
        plt.close(fig)
if __name__=="__main__":main()
