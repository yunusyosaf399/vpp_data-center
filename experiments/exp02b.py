"""EXP02b, stage 1: UTC market alignment and transparent 15-min workload scenarios."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT, read_csv, sha256
OUT=ROOT/"results"/"exp02b"
DT=.25
FORMAT="%b %d, %Y %I:%M %p"

def utc_index(labels):
    t=pd.DatetimeIndex(pd.to_datetime(labels,format=FORMAT,errors="raise"))
    # SMARD explicitly repeats fall-back local clock labels in acquisition order.
    t=t.tz_localize("Europe/Berlin",ambiguous="infer",nonexistent="raise").tz_convert("UTC")
    if t.has_duplicates or not t.is_monotonic_increasing:
        raise ValueError("Invalid UTC ordering")
    if len(t)>1 and not (np.diff(t.asi8)==900*10**9).all():
        raise ValueError("Missing or irregular UTC intervals")
    return t

def market_values(s):
    v=s.astype(str).str.strip()
    valid=v.str.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?")
    return pd.to_numeric(v.where(valid).str.replace(",","",regex=False),errors="coerce")

def select_file(prefix):
    p=sorted((ROOT/"smard").glob(prefix+"*202509302300_202609302300_Quarterhour*.csv"))
    if not p or len({sha256(f) for f in p})!=1:
        raise ValueError(f"Absent or conflicting market sources: {prefix}")
    return p[0]

def market():
    specs={
        "Day-ahead_prices":{"Germany/Luxembourg [€/MWh] Original resolutions":"price_eur_mwh"},
        "Actual_consumption":{"grid load [MWh] Original resolutions":"national_load_mwh"},
        "Actual_generation":{"Photovoltaics [MWh] Original resolutions":"national_pv_mwh","Wind onshore [MWh] Original resolutions":"national_wind_onshore_mwh","Wind offshore [MWh] Original resolutions":"national_wind_offshore_mwh"},
        "Forecasted_consumption":{"grid load [MWh] Original resolutions":"forecast_national_load_mwh"},
        "Forecasted_generation_Day-Ahead":{"Photovoltaics [MWh] Original resolutions":"forecast_national_pv_mwh","Wind onshore [MWh] Original resolutions":"forecast_national_wind_onshore_mwh","Wind offshore [MWh] Original resolutions":"forecast_national_wind_offshore_mwh"},
    }
    frames=[]; sources=[]
    for prefix,mapping in specs.items():
        p=select_file(prefix); raw=read_csv(p); ix=utc_index(raw["Start date"])
        d=pd.DataFrame({out:market_values(raw[col]).to_numpy() for col,out in mapping.items()},index=ix)
        if len(d)!=35040 or d.isna().any().any(): raise ValueError(f"Incomplete annual series {p.name}")
        if frames and not d.index.equals(frames[0].index): raise ValueError(f"Market UTC indexes differ: {p.name}")
        frames.append(d); sources.append({"file":p.name,"sha256":sha256(p)})
    m=pd.concat(frames,axis=1)
    m.index.name="utc_start"
    return m,sources

def session_library(d):
    d=d.copy()
    if len(d)!=32 or d.coverage_s.min()<890 or (d.coverage_s>901).any():
        raise ValueError("Unvalidated measured sessions")
    # Observed energy is preserved. Missing seconds in the 900s replay slot use
    # the observed time-weighted mean, explicitly an imputation.
    d["observed_energy_kwh"]=d.gpu_energy_kwh
    d["replay_kw"]=d.gpu_energy_kwh/(d.coverage_s/3600)
    if not np.allclose(d.replay_kw,d.gpu_mean_kw,rtol=1e-8):
        raise ValueError("Session energy identity failure")
    d["replay_energy_kwh"]=d.replay_kw*DT
    d["energy_adjustment_kwh"]=d.replay_energy_kwh-d.observed_energy_kwh
    return d

def cost_eur(power_kw,price):
    return np.asarray(power_kw)*DT*np.asarray(price)/1000

def scenarios(m,lib):
    # No correlation with price or national renewables is imposed.
    # Each active node draws a session configuration for a 1-hour block.
    # Blocks repeat the same mean four times, not raw sub-second traces.
    # Inactive nodes are assumed powered off; no idle load is measured.
    rng=np.random.default_rng(20261129)
    blocks=len(m)//4
    local=m.index[::4].tz_convert("Europe/Berlin")
    active=np.where((local.dayofweek<5)&(local.hour>=8)&(local.hour<18),64,32)
    result=[]; summary=[]
    for h in ("H100","B200"):
        for mix in (.25,.75):
            a=lib[(lib.hardware==h)&lib.task.str.contains("LLM")].replay_kw.to_numpy()
            b=lib[(lib.hardware==h)&lib.task.str.contains("Diffusion")].replay_kw.to_numpy()
            if not len(a) or not len(b): raise ValueError("Missing workload library")
            # Identical activity and workload draws across hardware, independent
            # empirical configuration draws within each group.
            common=np.random.default_rng(20261129+int(mix*100))
            llm=common.random((blocks,64))<mix
            mask=np.arange(64)[None,:]<active[:,None]
            gpu=np.where(llm,rng.choice(a,(blocks,64)),rng.choice(b,(blocks,64)))
            p=np.repeat(np.sum(gpu*mask,axis=1),4)
            it=p*1.3
            facility=it*1.4
            kwh=facility*DT
            cost=cost_eur(facility,m.price_eur_mwh)
            case=f"{h}_llm{int(mix*100)}"
            frame=pd.DataFrame({"case":case,"active_nodes":np.repeat(active,4),"gpu_kw":p,"it_kw_assumed":it,"facility_kw_assumed":facility,"facility_kwh_assumed":kwh,"price_eur_mwh":m.price_eur_mwh,"energy_only_cost_eur":cost},index=m.index)
            result.append(frame)
            summary.append({"case":case,"mean_facility_kw":float(facility.mean()),"peak_quarterhour_facility_kw":float(facility.max()),"annual_facility_mwh":float(kwh.sum()/1000),"annual_energy_only_cost_eur":float(cost.sum())})
    return pd.concat(result),summary

def save(fig,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff": kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    m,sources=market()
    d=session_library(pd.read_csv(ROOT/"results"/"exp02a"/"node_gpu_metrics.csv"))
    r,s=scenarios(m,d)
    m.to_csv(OUT/"aligned_market_utc.csv")
    d[["configuration","hardware","task","coverage_s","observed_energy_kwh","replay_energy_kwh","energy_adjustment_kwh"]].to_csv(OUT/"session_energy_audit.csv",index=False)
    r.to_csv(OUT/"scenario_timeseries.csv")
    pd.DataFrame(s).to_csv(OUT/"scenario_summary.csv",index=False)
    summary={"market_intervals":len(m),"utc_first":str(m.index[0]),"utc_last":str(m.index[-1]),"negative_price_intervals":int((m.price_eur_mwh<0).sum()),"price_min":float(m.price_eur_mwh.min()),"price_median":float(m.price_eur_mwh.median()),"price_max":float(m.price_eur_mwh.max()),"max_abs_replay_adjustment_pct":float((d.energy_adjustment_kwh.abs()/d.observed_energy_kwh*100).max()),"scenarios":s,"sources":sources,"limitations":["Synthetic independent session-mean replay, not actual annual data center traces or a validated scheduling policy.","Assumed 64 active nodes on weekday daytime and 32 otherwise; inactive nodes off, 30% non-GPU overhead, PUE 1.4; no dynamic thermal model.","National renewable generation is not local PV availability. No storage, tariff, demand charge, taxes, balancing, or export modeled.","Day-ahead energy prices applied as a hypothetical energy-only settlement; no forecast/controller results."]}
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2),flush=True)
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    fig,ax=plt.subplots(figsize=(7.09,2.8),layout="constrained")
    ax.hist(m.price_eur_mwh,bins=100,color="#0072B2");ax.axvline(0,color="0.4",ls="--")
    ax.set(xlabel="Day-ahead price (EUR/MWh)",ylabel="15-minute intervals");ax.grid(axis="y",alpha=.15)
    save(fig,"exp02b_annual_price_distribution")
    fig,axs=plt.subplots(2,1,figsize=(7.09,4.2),sharex=True,layout="constrained")
    week=m.index[:7*96]; t=np.arange(len(week))*DT
    axs[0].step(t,m.loc[week,"price_eur_mwh"],where="post",color="0.25",lw=.8)
    axs[0].set(ylabel="Price (EUR/MWh)")
    for case,g in r.groupby("case"):
        axs[1].step(t,g.loc[week,"facility_kw_assumed"],where="post",label=case.replace("_llm",", LLM "),lw=.9)
    axs[1].set(xlabel="Elapsed time (h)",ylabel="Scenario facility load (kW)")
    axs[1].legend(frameon=False,ncol=2,fontsize=8,loc="upper right")
    for a in axs:a.grid(alpha=.15)
    save(fig,"exp02b_market_and_scenario_load")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
