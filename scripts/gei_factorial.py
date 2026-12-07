"""Postprocess immutable EXP11b/c summaries; no new simulation or policy selection."""
import hashlib,json,csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def load(root,exp,run):
    p=root/exp/run
    m=json.loads((p/"manifest.json").read_text())
    assert str(m["workflow_run_id"])==run.split("-")[0]
    assert m["frozen_archive_commit"]=="8a7526f548bb09a0136576e3dca831c9fef17e82"
    raw=(p/"summary.json").read_bytes()
    rec=next(x for x in m["files"] if x["path"]=="summary.json")
    assert hashlib.sha256(raw).hexdigest()==rec["sha256"] and len(raw)==rec["bytes"]
    return json.loads(raw),rec["sha256"]

def write_csv(p,rows):
    with p.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)

def build(root,out):
    out.mkdir(parents=True,exist_ok=True)
    b,bhash=load(root,"exp11b","47619719920-1")
    c,chash=load(root,"exp11c","47626671761-1")
    assert b["selected_policy"]==c["selected_policy"]=="day_ramp_high"
    assert b["it_capacity_kw"]==c["it_capacity_kw"]==440
    assert len(b["test_results"])==120 and len(c["results"])==288
    labels=["Fixed IT, cost-only","Flexible IT, cost-only","Fixed IT, ramp-aware","Flexible IT, ramp-aware"]
    keys=[(0.,"day_cost"),(.3,"day_cost"),(0.,"day_ramp_high"),(.3,"day_ramp_high")]
    groups=[]
    for label,(frac,policy) in zip(labels,keys):
        rows=[x for x in b["test_results"] if x["grid_limit_kw"]==600 and x["flex_fraction"]==frac and x["policy"]==policy]
        assert len(rows)==4 and all(x["feasible"] for x in rows)
        groups.append(dict(controller=label,flex_fraction=frac,policy=policy,cost_eur=sum(x["objective_eur"] for x in rows),mean_p95_ramp_kw_h=float(np.mean([x["p95_abs_ramp_kw_h"] for x in rows]))))
    chosen=groups[3]
    compare=[]
    for q in groups[:3]:
        compare.append(dict(reference=q["controller"],cost_delta_pct=100*(chosen["cost_eur"]/q["cost_eur"]-1),ramp_delta_pct=100*(chosen["mean_p95_ramp_kw_h"]/q["mean_p95_ramp_kw_h"]-1)))
    rows=c["results"]
    lookup={(r["seed"],r["profile"],r["case"],r["grid_limit_kw"],r["flex_fraction"],r["policy"]):r for r in rows}
    assert len(lookup)==len(rows)
    pairs=[]
    for x in rows:
        if (x["grid_limit_kw"],x["flex_fraction"],x["policy"])!=(600,.3,"day_ramp_high"):continue
        for label,(frac,policy) in zip(labels[:3],keys[:3]):
            y=lookup[x["seed"],x["profile"],x["case"],600,frac,policy]
            assert x["feasible"] and y["feasible"]
            pairs.append(dict(seed=x["seed"],profile=x["profile"],case=x["case"],reference=label,cost_delta_pct=100*(x["objective_eur"]/y["objective_eur"]-1),ramp_delta_pct=100*(x["p95_abs_ramp_kw_h"]/y["p95_abs_ramp_kw_h"]-1)))
    assert len(pairs)==72
    stats=[]
    for label in labels[:3]:
        z=[p for p in pairs if p["reference"]==label]
        assert len(z)==24
        a=np.array([p["cost_delta_pct"] for p in z]);r=np.array([p["ramp_delta_pct"] for p in z])
        stats.append(dict(reference=label,cost_mean=float(a.mean()),cost_min=float(a.min()),cost_max=float(a.max()),ramp_mean=float(r.mean()),ramp_min=float(r.min()),ramp_max=float(r.max()),both_improve=int(((a<0)&(r<0)).sum())))
    assert [s["both_improve"] for s in stats]==[21,0,1]
    assert round(compare[2]["cost_delta_pct"],2)==-10.12 and round(compare[2]["ramp_delta_pct"],2)==31.18
    write_csv(out/"factorial_73day.csv",groups)
    write_csv(out/"factorial_73day_contrasts.csv",compare)
    write_csv(out/"robustness_paired_contrasts.csv",pairs)
    write_csv(out/"robustness_contrast_summary.csv",stats)
    # Complete archived case metrics, including failures, in machine-readable supplement.
    diagnostics=[]
    for x in b["test_results"]:
        diagnostics.append({k:x[k] for k in ("case","grid_limit_kw","flex_fraction","deadline_hours","policy","feasible","objective_eur","unserved_mwh","unserved_intervals","max_unserved_kw","max_backlog_kwh","max_overdue_kwh","terminal_backlog_kwh","terminal_soc_error_kwh","max_room_c","max_mandatory_overload_kw","peak_grid_kw","p95_abs_ramp_kw_h","fallback_intervals","action_projection_intervals","p95_solver_seconds")})
    write_csv(out/"all_120_case_diagnostics.csv",diagnostics)
    plt.rcParams.update({"font.size":9,"pdf.fonttype":42,"svg.fonttype":"none","axes.spines.top":False,"axes.spines.right":False})
    colors=["#777777","#D55E00","#0072B2","#009E73"]
    def save(fig,name):
        for ext,dpi in (("pdf",None),("svg",None),("png",600),("tiff",1000)):
            kw={"dpi":dpi} if dpi else {}
            if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
            fig.savefig(out/(name+"."+ext),bbox_inches="tight",**kw)
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(7.09,3.8),layout="constrained")
    for i,r in enumerate(groups):
        x=r["mean_p95_ramp_kw_h"];y=r["cost_eur"]/1000
        ax.scatter(x,y,s=90,c=colors[i],marker="D" if i>=2 else "o",label=r["controller"],edgecolors="white",linewidth=.7,zorder=3)
    # Connect same-policy fixed/flexible pairs; no interpolation/continuous Pareto claim.
    for i,j in [(0,1),(2,3)]:
        ax.plot([groups[i]["mean_p95_ramp_kw_h"],groups[j]["mean_p95_ramp_kw_h"]],[groups[i]["cost_eur"]/1000,groups[j]["cost_eur"]/1000],color=colors[j],alpha=.5,ls="--",lw=1)
    ax.set(xlabel="Mean P95 absolute import ramp (kW/h)",ylabel="Summed energy + wear cost (kEUR)",title="600 kW | 73-day matched four-way comparison")
    ax.grid(alpha=.18);ax.legend(frameon=False,fontsize=8,ncol=2,loc="upper center",bbox_to_anchor=(.5,-.2))
    save(fig,"Fig09_factorial")
    fig,axs=plt.subplots(1,3,figsize=(7.5,3.4),sharex=True,sharey=True,layout="constrained")
    titles=["Fixed IT\ncost-only","Flexible IT\ncost-only","Fixed IT\nramp-aware"]
    for ax,label,title in zip(axs,labels[:3],titles):
        z=[p for p in pairs if p["reference"]==label]
        for prof,color,mark in [("synchronized","#0072B2","o"),("staggered_correlated_idle","#D55E00","^")]:
            q=[p for p in z if p["profile"]==prof]
            ax.scatter([p["ramp_delta_pct"] for p in q],[p["cost_delta_pct"] for p in q],c=color,marker=mark,s=20,alpha=.8,label="Synchronized" if prof=="synchronized" else "Staggered bundle")
        ax.axhline(0,color=".4",lw=.8);ax.axvline(0,color=".4",lw=.8);ax.set_title(title);ax.grid(alpha=.15)
        ax.set_xlabel("Ramp change (%)")
    axs[0].set_ylabel("Cost change (%)")
    axs[1].legend(frameon=False,fontsize=7,loc="upper center",bbox_to_anchor=(.5,-.22),ncol=2)
    save(fig,"Fig10_robustness_three_references")
    manifest={"input_summary_sha256":{"EXP11b":bhash,"EXP11c":chash},"source_runs":["47619719920-1","47626671761-1"],"method":"Exact postprocessing of archived predeclared cases; no simulation rerun; costs summed, ramp ratio of means in 73-day; per-pair percent in robustness.","files":{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in out.iterdir() if f.is_file()}}
    (out/"factorial_manifest.json").write_text(json.dumps(manifest,indent=2))
    return out/"Fig09_factorial.png",out/"Fig10_robustness_three_references.png",manifest
