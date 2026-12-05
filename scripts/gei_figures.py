"""Publication figures from the immutable GEI evidence archive; no simulations rerun."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Patch
from PIL import Image

RUN="47480627524-1"
SOURCE="9efc097165f3909cae6055bc184035b26b9d73ed"
ARCHIVE="8a7526f548bb09a0136576e3dca831c9fef17e82"
CASES=["B200_llm25","B200_llm75","H100_llm25","H100_llm75"]
LABELS=["B200\n25% LLM","B200\n75% LLM","H100\n25% LLM","H100\n75% LLM"]
BLUE="#356A93"; ORANGE="#D17A24"; GRAY="#767676"; TEAL="#187B75"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.labelsize":9,"axes.titlesize":10,"axes.spines.top":False,"axes.spines.right":False,"axes.linewidth":.7,"xtick.labelsize":8,"ytick.labelsize":8,"legend.fontsize":8,"pdf.fonttype":42,"ps.fonttype":42,"svg.fonttype":"none","savefig.facecolor":"white"})

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    a=parser.parse_args(); root=a.archive;out=a.out
    out.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((root/"manifest.json").read_text())
    assert str(manifest["workflow_run_id"])==RUN.split("-")[0] and manifest["source_commit"]==SOURCE
    inventory={f["path"]:f for f in manifest["files"]}
    consumed={}
    def read(rel):
        p=root/rel
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        assert h==inventory[rel]["sha256"],rel
        consumed[rel]=h
        return p
    def load(exp,key="results"):
        return pd.DataFrame(json.loads(read(exp+"/summary.json").read_text())[key])
    caps={}; produced=[]
    def save(fig,name,cap):
        caps[name]=cap
        for ext,dpi in (("pdf",None),("svg",None),("png",600),("tiff",1000)):
            p=out/f"{name}.{ext}"; kw={"dpi":dpi} if dpi else {}
            if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
            fig.savefig(p,**kw)
            entry=dict(path=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
            if dpi:
                with Image.open(p) as im:
                    assert abs(im.info["dpi"][0]-dpi)<1 and abs(im.info["dpi"][1]-dpi)<1
                    entry.update(pixels=list(im.size),dpi=[float(v) for v in im.info["dpi"]])
            produced.append(entry)
        plt.close(fig)
    def panel(ax,label,title):
        ax.set_title(f"({label})  {title}",loc="left",fontweight="medium",pad=8)
        ax.set_axisbelow(True);ax.grid(axis="y",alpha=.22,linewidth=.6)
    def pair(ax,x,v1,v2,ylabel,labels=LABELS):
        ax.bar(x-.19,v1,.36,color=BLUE,label="Fixed")
        ax.bar(x+.19,v2,.36,color=ORANGE,hatch="//",edgecolor="#854B15",linewidth=.4,label="Flexible")
        ax.set(xticks=x,xticklabels=labels,ylabel=ylabel);ax.set_ylim(bottom=0)
    # Figure 1: explanatory system/controller diagram, drawn from frozen source architecture.
    fig,ax=plt.subplots(figsize=(7,3.8),layout="constrained");ax.set(xlim=(0,10),ylim=(0,5));ax.axis("off")
    def box(x,y,w,h,t,fc):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.06",facecolor=fc,edgecolor="#35434B",linewidth=.8))
        ax.text(x+w/2,y+h/2,t,ha="center",va="center",fontsize=8.5)
    def arrow(x,y,X,Y,style="-"):
        ax.annotate("",xy=(X,Y),xytext=(x,y),arrowprops=dict(arrowstyle="->",color="#35434B",lw=.9,linestyle=style))
    box(.2,3.8,2.4,.85,"GPU session library\nSynthetic IT arrivals","#E6EFF6")
    box(.2,2.25,2.4,.85,"SMARD prices\nPersistence forecasts","#E6EFF6")
    box(.2,.7,2.4,.85,"Synthetic PV, ambient\nSOC and queue state","#E6EFF6")
    box(3.35,2.1,2.75,1.35,"Rolling joint LP\n8 h horizon\nHourly replanning","#F9EDDA")
    box(6.8,3.8,2.95,.85,"FIFO deadline guard\nScheduled IT demand","#E1F1EC")
    box(6.8,2.25,2.95,.85,"Exact RC thermal replay\nRequested facility demand","#E1F1EC")
    box(6.8,.7,2.95,.85,"Battery projection / AC bus\nGrid import, SOC, shortage","#E1F1EC")
    for y in (4.225,2.675,1.125):arrow(2.6,y,3.35,2.775)
    arrow(6.1,2.775,6.8,4.225);arrow(8.275,3.8,8.275,3.1);arrow(8.275,2.25,8.275,1.55)
    arrow(6.1,2.45,6.8,1.125)
    ax.annotate("",xy=(4.72,2.1),xytext=(6.8,.95),arrowprops=dict(arrowstyle="->",connectionstyle="arc3,rad=-.28",linestyle="--",color=GRAY,lw=.9))
    ax.text(4.5,.38,"State feedback; 15-min dispatch",ha="center",fontsize=8,color=GRAY)
    save(fig,"Fig01_system","Measurement-informed synthetic demand and causal joint scheduling. The rolling LP uses historical forecasts and observed states; FIFO and physical projection constrain executed requests. Thermal and work outcomes are conditional on supply adequacy.")
    # Figure 2: empirical per-session GPU means, not facility power.
    d=pd.read_csv(read("exp02a/node_gpu_metrics.csv"))
    assert len(d)==32
    fig,ax=plt.subplots(figsize=(7,3.2),layout="constrained")
    for i,(hardware,task) in enumerate([(h,t) for h in ("B200","H100") for t in ("Diffusion","LLM")]):
        v=d[(d.hardware==hardware)&d.task.str.contains(task)].gpu_mean_kw.to_numpy()
        xx=i+np.linspace(-.13,.13,len(v));ax.scatter(xx,np.sort(v),s=22,color=BLUE if hardware=="B200" else TEAL,zorder=3)
        ax.plot([i-.25,i+.25],[np.median(v)]*2,color="#202020",lw=2,zorder=4)
        ax.text(i,.13,f"n={len(v)}",ha="center",fontsize=8)
    ax.set(xticks=range(4),xticklabels=["B200\nDiffusion","B200\nLLM","H100\nDiffusion","H100\nLLM"],ylabel="Mean GPU power per 8-GPU node (kW)",ylim=(0,None));ax.grid(axis="y",alpha=.2)
    save(fig,"Fig02_gpu_sessions","Session-level mean GPU board power from 32 measured H100/B200 node sessions. Points denote configurations and horizontal black lines denote medians. These are not facility-power observations. Source: Elsayed et al., doi:10.6084/m9.figshare.31654879; redistribution rights require clarification.")
    # Figure 3: economic comparison and shortage separately; feasibility annotated.
    agg=load("exp09","aggregate"); methods=["Joint flexible","Joint fixed","MILP oracle","MPC","price_rule","SAC","Q-learning","self_consumption","pv_only","Heuristic flexible"]
    names=["Joint flexible","Joint fixed","MILP (fixed IT)","MPC","Price rule","SAC","Q-learning","Self-consumption","PV only","Heuristic flexible"]
    g6=agg[agg.grid_limit_kw==600].set_index("controller").loc[methods];g3=agg[agg.grid_limit_kw==350].set_index("controller").loc[methods]
    fig,axs=plt.subplots(1,2,figsize=(7,4.6),sharey=True,layout="constrained");j=np.arange(len(methods))
    for ax,g,col,scale,title,lab in [(axs[0],g6,"total_objective_eur",.001,"600 kW: feasible cost","Cost (kEUR)"),(axs[1],g3,"total_unserved_mwh",1000,"350 kW: shortage","Unserved energy (kWh)")]:
        v=g[col].to_numpy(float)*scale;finite=v[np.isfinite(v)];maxv=max(finite)*1.32
        for i,k in enumerate(v):
            c=ORANGE if methods[i]=="Joint flexible" else GRAY if methods[i]=="MILP oracle" else BLUE
            if np.isfinite(k):ax.barh(i,k,height=.56,color=c);ax.text(k+maxv*.015,i,f"{int(g.feasible.iloc[i])}/4",va="center",fontsize=7.4)
            else:ax.text(maxv*.025,i,f"Infeasible ({int(g.feasible.iloc[i])}/4)",va="center",fontsize=7.4,color="#854B15")
        ax.set(xlim=(0,maxv),xlabel=lab);ax.grid(axis="x",alpha=.2);ax.set_title(title,fontsize=9)
    axs[0].set(yticks=j,yticklabels=names);axs[0].invert_yaxis()
    save(fig,"Fig03_controller_comparison","Aggregate cost at 600 kW is shown only when all four alternative workload scenarios are feasible; 350 kW shortage is summed over all scenarios. Labels give feasible counts out of four. The heuristic flexible case at 600 kW is infeasible because of workload constraints despite zero electricity shortage. Fixed-IT MILP differs in workload flexibility.")
    # Figure 4: deterministic first 48 h of a feasible B200 75% LLM, 600 kW trajectory.
    t=pd.read_csv(read("exp07b/timeseries_B200_llm75_600.csv.gz"))
    t=t[(t.flex_fraction==.3)&(t.deadline_hours==4)].sort_values("utc_start").iloc[:192]
    assert len(t)==192 and t.unserved_kw.max()<1e-6
    h=np.arange(len(t)+1)*.25
    def interval(v): return np.r_[v.to_numpy(),v.iloc[-1]]
    fig,axs=plt.subplots(3,1,figsize=(7,5.3),sharex=True,layout="constrained")
    axs[0].step(h,interval(t.original_it_kw),where="post",color=BLUE,label="Original IT",lw=1);axs[0].step(h,interval(t.scheduled_it_kw),where="post",color=ORANGE,label="Scheduled IT",lw=1);axs[0].set_ylim(0,480);axs[0].legend(ncol=2,frameon=False,loc="upper right");axs[0].set_ylabel("IT power (kW)");panel(axs[0],"a","Workload")
    axs[1].step(h,interval(t.facility_kw),where="post",color=GRAY,label="Facility demand",lw=1);axs[1].step(h,interval(t.grid_import_kw),where="post",color=BLUE,label="Grid import",lw=1);axs[1].axhline(600,color=ORANGE,ls="--",lw=.8,label="Grid limit");axs[1].set_ylim(0,720);axs[1].legend(ncol=3,frameon=False,loc="upper right");axs[1].set_ylabel("Power (kW)");panel(axs[1],"b","Electrical operation")
    axs[2].plot(h,np.r_[t.soc_start_kwh.iloc[0],t.soc_end_kwh.to_numpy()],color=TEAL,label="Stored energy",lw=1);axs[2].set(ylabel="Stored energy (kWh)",xlabel="Hours from evaluation start",xlim=(0,48));panel(axs[2],"c","Battery state")
    save(fig,"Fig04_dispatch","First 48 h of the 73-day evaluation, B200 75% LLM, 600 kW, 30% flexible IT and 4 h deadline. Window chosen by fixed position, not best performance. Requested facility demand and grid import are shown alongside IT scheduling and stored battery energy.")
    # Figure 5: grid tradeoffs matched by case.
    d=load("exp10d");g=d[d.grid_limit_kw==600]
    fixed=g[g.flex_fraction==0].set_index("case").loc[CASES];flex=g[(g.flex_fraction==.3)&(g.deadline_hours==4)].set_index("case").loc[CASES]
    assert fixed.feasible.all() and flex.feasible.all()
    fig,axs=plt.subplots(2,2,figsize=(7,5),layout="constrained");x=np.arange(4)
    for ax,letter,col,lab,title,scale in zip(axs.flat,"abcd",["peak_grid_kw","ramp_abs_p95_kw_h","battery_efc","pv_utilization_fraction"],["Peak import (kW)","Absolute ramp P95 (kW/h)","Equivalent full cycles","Noncurtailed PV (%)"],["Peak demand","Grid variability","Battery cycling","PV utilization"],[1,1,1,100]):
        pair(ax,x,fixed[col]*scale,flex[col]*scale,lab);panel(ax,letter,title)
    axs[0,0].set_ylim(0,740);axs[0,0].legend(frameon=False,ncol=2,loc="upper left")
    save(fig,"Fig05_grid_tradeoffs","Matched feasible fixed and 30%/4 h flexible cases at 600 kW. Ramps are calculated from successive 15-min averages. PV utilization is noncurtailed generation, not evidence of renewable battery discharge. All four alternatives show higher P95 ramps with flexible operation.")
    # Figure 6: expanded feasible-set benchmark, explicit failure marks.
    b=load("exp10c");fig,axs=plt.subplots(1,2,figsize=(7,3.5),sharey=True,layout="constrained")
    for ax,lim in zip(axs,[350,600]):
        g=b[b.grid_limit_kw==lim].set_index("case").loc[CASES]
        for offset,v,color,label in [(-.24,g.lp_lower_bound_eur,GRAY,"LP bound"),(0,g.milp.map(lambda z:z["objective_eur"]),TEAL,"MILP"),(.24,g.causal_objective_eur,ORANGE,"Causal")]:
            val=v.to_numpy(float)/1000;ax.bar(x+offset,val,.22,color=color,label=label)
            for i,k in enumerate(val):
                if not np.isfinite(k):ax.text(i+offset,.4,"×",ha="center",va="bottom",fontsize=11,color="#A34A14")
        ax.set(xticks=x,xticklabels=LABELS,title=f"{lim} kW");ax.grid(axis="y",alpha=.2)
    axs[0].set_ylabel("Objective (kEUR)");axs[1].legend(frameon=False,loc="upper right")
    save(fig,"Fig06_benchmark","Perfect-foresight LP and MILP optimize cooling up to 27°C; the causal controller targets 24°C. Thus the benchmark has an expanded feasible set. Crosses mark infeasible causal cases (not zero cost). Eight MILP incumbents have relative gaps at most 0.5%.")
    # Figure 7: stress results with categorical bars, aggregate by regime.
    d=load("exp10e");st=["reference","forecast_under","forecast_over","hot_low_pv","grid_forecast","compound_severe"];sl=["Ref.","Under","Over","Hot/PV","Grid","Severe"];x=np.arange(6)
    fig,axs=plt.subplots(2,2,figsize=(7,5.2),layout="constrained")
    for k,lim in enumerate([350,600]):
        g=d[d.reference_grid_kw==lim]
        q=[g[(g.flex_fraction>0)==f].groupby("stress").agg(shortage=("unserved_mwh","sum"),feasible=("feasible","sum")).reindex(st) for f in (False,True)]
        pair(axs[0,k],x,q[0].shortage,q[1].shortage,"Unserved energy (MWh)",sl);panel(axs[0,k],"ab"[k],f"{lim} kW reference")
        pair(axs[1,k],x,q[0].feasible,q[1].feasible,"Feasible cases (of 4)",sl);axs[1,k].set_ylim(0,4.4);axs[1,k].set_yticks(range(5));panel(axs[1,k],"cd"[k],f"{lim} kW reference")
    axs[0,0].legend(frameon=False,ncol=2)
    save(fig,"Fig07_compound_stress","Aggregate shortage and feasible case counts for six deterministic stress environments, fixed and flexible control. Ref. = reference; Under/Over = forecast biases; Hot/PV = hot and low PV; Grid = grid and forecast stress; Severe = compound stress. Grid ratings identify reference regimes; actual capacity is reduced in Grid and Severe. Panels (a) and (b) have different scales. Cost comparisons are confined to jointly feasible pairs and tabulated separately.")
    # Figure 8: later-price replay, modified forecast protocol.
    d=load("exp10b");fig,axs=plt.subplots(1,2,figsize=(7,3.3),layout="constrained");x=np.arange(4)
    g=d[d.grid_limit_kw==600];f=g[g.flex_fraction==0].set_index("case").loc[CASES];v=g[g.flex_fraction>0].set_index("case").loc[CASES]
    pair(axs[0],x,f.objective_eur/1000,v.objective_eur/1000,"Objective (kEUR)");panel(axs[0],"a","600 kW: all feasible")
    g=d[d.grid_limit_kw==350];f=g[g.flex_fraction==0].set_index("case").loc[CASES];v=g[g.flex_fraction>0].set_index("case").loc[CASES]
    pair(axs[1],x,f.unserved_mwh*1000,v.unserved_mwh*1000,"Unserved energy (kWh)");panel(axs[1],"b","350 kW: 2/4 vs 1/4 feasible")
    axs[0].set_ylim(0,10.5);axs[0].legend(frameon=False,ncol=2,loc="upper right")
    save(fig,"Fig08_later_period","Five-day later SMARD price replay, 22–27 November 2026 UTC. Daily instead of weekly IT persistence is used due to missing price observations. Synthetic demand derives from the same empirical session library; no independent measured facility validation.")
    assert len(produced)==32
    (out/"captions.md").write_text("# Main manuscript figures\n\n"+ "\n\n".join(f"**{n[:5]}.** {c}" for n,c in caps.items())+"\n",encoding="utf-8")
    (out/"figure_manifest.json").write_text(json.dumps(dict(run=RUN,source_commit=SOURCE,archive_commit=ARCHIVE,inputs=consumed,outputs=produced,notes=["Provisional 7-inch double-column layout; confirm current publisher template.","Dataset redistribution rights not resolved.","No new simulation; derived from frozen numerical evidence."]),indent=2))
    print("GEI figures:",len(caps),"formats:",len(produced),"verified input hashes:",len(consumed))
if __name__=="__main__":main()
