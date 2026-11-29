"""EXP02a: measured CPU+GPU component power and scenario-based facility sizing."""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT, RAW, read_csv, sha256, time_axis, metrics, num, save as _save

OUT=ROOT/"results"/"exp02a"
IN=ROOT/"results"/"exp01"

def facility_kw(component_kw, nodes, overhead, pue):
    if nodes<1 or overhead<0 or pue<1 or component_kw<0:
        raise ValueError("Invalid sizing parameters")
    return component_kw*nodes*(1+overhead)*pue

def match_key(path):
    return Path(path).name.replace("_H100_","_").replace("_B200_","_")

def save(fig, stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kwargs={"dpi":dpi} if dpi else {}
        if ext=="tiff": kwargs["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kwargs)
    plt.close(fig)

def market_audit():
    rows=[]
    for f in sorted((ROOT/"smard").glob("*.csv")):
        df=read_csv(f)
        start=pd.to_datetime(df["Start date"],format="%b %d, %Y %I:%M %p",errors="coerce")
        end=pd.to_datetime(df["End date"],format="%b %d, %Y %I:%M %p",errors="coerce")
        diff=start.diff().dt.total_seconds()
        durations=(end-start).dt.total_seconds()
        numeric={}
        for c in df.columns[2:]:
            v=pd.to_numeric(df[c].astype(str).str.replace(",","",regex=False).str.strip(),errors="coerce")
            numeric[c]={"valid":int(v.notna().sum()),"missing":int(v.isna().sum()),"min":None if v.isna().all() else float(v.min()),"median":None if v.isna().all() else float(v.median()),"max":None if v.isna().all() else float(v.max())}
        rows.append({"file":f.name,"sha256":sha256(f),"rows":len(df),"first_label":str(start.iloc[0]),"last_label":str(start.iloc[-1]),"invalid_timestamps":int(start.isna().sum()+end.isna().sum()),"duplicate_start_labels":int(start.duplicated().sum()),"non_900s_start_steps":int((diff.iloc[1:]!=900).sum()),"non_900s_interval_labels":int((durations!=900).sum()),"timezone":"unverified; labels only, no UTC conversion or joining performed","numeric_summary":numeric})
    return rows

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    old=pd.read_csv(IN/"workload_metrics.csv")
    nodes=old[old.hardware.isin(["B200","H100"])]
    rows=[]
    for r in nodes.itertuples(index=False):
        f=ROOT/r.path
        if sha256(f)!=r.sha256: raise ValueError(f"Changed source {f}")
        df=read_csv(f)
        names=["cpu_power_W"]+[f"gpu{i}_power_W" for i in range(8)]
        if not set(names).issubset(df.columns): raise ValueError(f"Missing explicit component schema: {f}")
        v=pd.concat([num(df[c]) for c in names],axis=1)
        v=v.where(v>=0)
        t,source=time_axis(df,.02)
        if source!="parsed_timestamp": raise ValueError(f"Unverified node time: {f}")
        # Require all CPU+GPU measurements; use same valid mask for each component.
        valid=v.notna().all(axis=1)
        cpu=v.iloc[:,0].where(valid).to_numpy(float)
        gpu=v.iloc[:,1:].sum(axis=1,min_count=8).where(valid).to_numpy(float)
        try:
            m=metrics(t,cpu+gpu,.02)
        except ValueError:
            print("COMPONENT_DIAGNOSTIC", r.path, json.dumps({c: {"valid_nonnegative": int(v[c].notna().sum()), "raw_examples": df[c].astype(str).head(5).tolist()} for c in names}), flush=True)
            continue
        cm=metrics(t,cpu,.02); gm=metrics(t,gpu,.02)
        if not np.isclose(m["gpu_energy_kwh"],cm["gpu_energy_kwh"]+gm["gpu_energy_kwh"]): raise AssertionError("Component energy balance")
        rows.append({"path":r.path,"configuration":match_key(r.path),"hardware":r.hardware,"task":r.task,"coverage_s":m["covered_s"],"valid_samples":m["valid_samples"],"samples":m["samples"],"cpu_mean_kw":cm["mean_kw"],"gpu_mean_kw":gm["mean_kw"],"component_mean_kw":m["mean_kw"],"component_peak_kw":m["peak_kw"],"component_energy_kwh":m["gpu_energy_kwh"]})
    d=pd.DataFrame(rows)
    if len(d)!=32 or d.coverage_s.min()<890:
        d.to_csv(OUT/"partial_component_diagnostics.csv",index=False)
        raise ValueError(f"Node completeness gate failed: {len(d)}/32 sessions")
    d.to_csv(OUT/"node_component_metrics.csv",index=False)
    w=d.pivot(index="configuration",columns="hardware",values="component_mean_kw").dropna()
    w["increase_pct"]=(w["B200"]/w["H100"]-1)*100
    w.to_csv(OUT/"matched_node_components.csv")
    scenario=[]
    for (h,task),g in d.groupby(["hardware","task"]):
        for n in (16,64,128):
            for overhead in (0.,.1,.2):
                for pue in (1.2,1.4,1.6):
                    for quantile in (.1,.5,.9):
                        component=float(g.component_mean_kw.quantile(quantile))
                        scenario.append({"hardware":h,"task":task,"nodes":n,"unmeasured_it_overhead_fraction":overhead,"assumed_pue":pue,"empirical_session_quantile":quantile,"component_kw_per_node":component,"scenario_facility_kw":facility_kw(component,n,overhead,pue)})
    sc=pd.DataFrame(scenario)
    sc.to_csv(OUT/"facility_sizing_scenarios.csv",index=False)
    audit=market_audit()
    (OUT/"smard_audit.json").write_text(json.dumps(audit,indent=2,ensure_ascii=False),encoding="utf-8")
    agg=d.groupby(["hardware","task"]).agg(sessions=("path","size"),cpu_kw=("cpu_mean_kw","median"),gpu_kw=("gpu_mean_kw","median"),component_kw=("component_mean_kw","median"),component_peak_kw=("component_peak_kw","median"))
    agg.to_csv(OUT/"node_component_summary.csv")
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    fig,ax=plt.subplots(figsize=(3.54,3.15),layout="constrained")
    lim=max(w.B200.max(),w.H100.max())*1.08
    ax.plot([0,lim],[0,lim],ls="--",color="0.5",lw=.8,label="Equal power")
    for prefix,label,marker in [("Image","Diffusion","o"),("LLM","LLM","s")]:
        sel=w.index.str.startswith(prefix)
        ax.scatter(w.loc[sel,"H100"],w.loc[sel,"B200"],marker=marker,label=label,s=25,edgecolors="black",linewidths=.4)
    ax.set(xlim=(0,lim),ylim=(0,lim),xlabel="H100 CPU + GPU power (kW)",ylabel="B200 CPU + GPU power (kW)")
    ax.set_aspect("equal"); ax.legend(frameon=False); ax.grid(alpha=.15)
    save(fig,"exp02a_matched_component_power")
    fig,ax=plt.subplots(figsize=(7.09,3.0),layout="constrained")
    labels=[f"{h}\n{'LLM' if 'LLM' in t else 'Diffusion'}" for h,t in agg.index]
    x=np.arange(len(agg))
    # Medians of CPU/GPU are shown separately, not stacked as if median sums.
    ax.bar(x-.18,agg.cpu_kw,width=.36,label="CPU",color="#E69F00")
    ax.bar(x+.18,agg.gpu_kw,width=.36,label="GPU",color="#0072B2")
    ax.set(xticks=x,xticklabels=labels,ylabel="Median mean component power (kW)")
    ax.legend(frameon=False); ax.grid(axis="y",alpha=.2)
    save(fig,"exp02a_component_breakdown")
    fig,ax=plt.subplots(figsize=(7.09,3.1),layout="constrained")
    subset=sc[(sc.unmeasured_it_overhead_fraction==.1)&(sc.assumed_pue==1.4)]
    for (h,t),g in subset.groupby(["hardware","task"]):
        p=g.pivot(index="nodes",columns="empirical_session_quantile",values="scenario_facility_kw").sort_index()
        lab=f"{h}, {'LLM' if 'LLM' in t else 'diffusion'}"
        line,=ax.plot(p.index,p[.5],marker="o",label=lab)
        ax.fill_between(p.index,p[.1],p[.9],alpha=.12,color=line.get_color())
    ax.set(xlabel="Number of simultaneously active nodes",ylabel="Scenario facility power (kW)")
    ax.legend(frameon=False,ncol=2); ax.grid(alpha=.2)
    save(fig,"exp02a_facility_sizing_scenario")
    summary={"node_sessions":len(d),"minimum_coverage_s":float(d.coverage_s.min()),"matched_pairs":len(w),"median_paired_component_increase_pct":float(w.increase_pct.median()),"pairs_B200_higher":int((w.B200>w.H100).sum()),"component_summary":json.loads(agg.reset_index().to_json(orient="records")),"scenario_reference_64_nodes":json.loads(sc[(sc.nodes==64)&(sc.unmeasured_it_overhead_fraction==.1)&(sc.assumed_pue==1.4)&(sc.empirical_session_quantile==.5)].to_json(orient="records")),"market_timestamp_audit":[{k:v for k,v in r.items() if k!="numeric_summary"} for r in audit],"limitations":["CPU+GPU component measurements are not total node IT power.","Facility scaling is an assumed synchronized active-node scenario, not a measured site or annual trace.","No inference of training efficiency, no time alignment of independent datasets, no actual cooling dynamics."]}
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2),flush=True)
    return 0

if __name__=="__main__":
    sys.exit(main())
