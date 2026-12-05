"""EXP10b: later SMARD price replay, synthetic workload; not independent site validation."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT,read_csv,sha256
from experiments.exp02b import utc_index,market_values,session_library,scenarios
from experiments.exp02c import simulate
from experiments.exp04 import CFG,DT,VAL
from experiments.exp07b import run
OUT=ROOT/"results/exp10b"
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    p=ROOT/"smard/Day-ahead_prices_202611172200_202611282200_Quarterhour.csv"
    raw=read_csv(p);ix=utc_index(raw["Start date"])
    price=market_values(raw["Germany/Luxembourg [€/MWh] Original resolutions"])
    # Select the longest contiguous valid whole-day segment; never impute prices.
    valid=price.notna().to_numpy(); edges=np.flatnonzero(np.diff(np.r_[False,valid,False]))
    segments=list(zip(edges[::2],edges[1::2])); segments.sort(key=lambda z:z[1]-z[0],reverse=True)
    if not segments or segments[0][1]-segments[0][0]<3*96:
        raise ValueError(f'Insufficient contiguous prices: rows={len(ix)}, valid={valid.sum()}, segments={segments}')
    left,right=segments[0];right=left+((right-left)//96)*96
    ix=ix[left:right];price=price.iloc[left:right].reset_index(drop=True)
    old=pd.read_csv(ROOT/"results/exp02c/thermal_timeseries.csv.gz")
    old=old[old.thermal_scenario=="reference"]
    assert ix[0]>pd.to_datetime(old.utc_start,utc=True).max()
    m=pd.DataFrame({"price_eur_mwh":price.to_numpy()},index=ix)
    lib=session_library(pd.read_csv(ROOT/"results/exp02a/node_gpu_metrics.csv"))
    # New workload draws from same empirical library, not independent measured workload.
    # Rotate session ordering to avoid replaying the identical original draw sequence.
    lib=lib.sample(frac=1,random_state=20261203).reset_index(drop=True)
    synth,_=scenarios(m,lib)
    start=96;rows=[]
    for case,d in synth.groupby("case"):
        d=d.reset_index(drop=True)
        thermal,_=simulate(d,ix,dict(name="reference",ambient_offset_c=0.,c_kwh_k=40.,ua_kw_k=2.,cap_kw_th=600.))
        cap=float(old[old.case==case].sort_values("utc_start").it_kw_assumed.iloc[:VAL].max())
        for lim in (350.,600.):
            for frac,h in [(0.,1),(.1,2) if lim==350 else (.3,4)]:
                s,f=run(thermal,dict(CFG,grid_import_kw=lim),frac,int(h/DT),start_index=start,capacity_ceiling=cap,it_lag=96)
                s.update(case=case,grid_limit_kw=lim,flex_fraction=frac,deadline_hours=h,intervals=len(f))
                rows.append(s);f.to_csv(OUT/f"ts_{case}_{int(lim)}_{frac}.csv.gz",index=False,compression="gzip")
    a=pd.DataFrame(rows);a.to_csv(OUT/"external_price_replay.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps({"results":rows,"price_file":p.name,"sha256":sha256(p),"warmup_intervals":start,"evaluation_first":str(ix[start]),"evaluation_last":str(ix[-1]),"limitations":["Later nonoverlapping SMARD market price file already present in repository; not prospectively blinded.","One day of history for both price and IT persistence forecasts; modified forecast protocol due to missing market data; evaluation length determined by contiguous valid whole-day coverage; terminal 24h policy retained.","Synthetic workload from same measured session library, reordered deterministically; synthetic ambient and PV.","No independent measured facility load or weather validation; no claim of external site generalization.","Fixed controller settings from earlier exploratory evaluation."]},indent=2,allow_nan=False))
    fig,axs=plt.subplots(2,2,figsize=(7,5),layout="constrained")
    for ax,(case,g) in zip(axs.flat,a.groupby("case")):
        ax.bar(np.arange(len(g)),g.unserved_mwh*1000);ax.set(title=case,ylabel="Unserved energy (kWh)",xticks=np.arange(len(g)),xticklabels=[f"{l:g} / {f:.0%}" for l,f in zip(g.grid_limit_kw,g.flex_fraction)])
        ax.tick_params(axis="x",labelrotation=25)
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"exp10b_reliability.{ext}",**kw)
    plt.close(fig)
if __name__=="__main__":main()
