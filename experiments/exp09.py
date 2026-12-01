"""EXP09: reproducible synthesis of same-run experimental summaries."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
OUT=ROOT/"results/exp09"
def read(name):return json.loads((ROOT/"results"/name/"summary.json").read_text())
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    src={p:read(p) for p in ["exp04","exp05","exp05b","exp06","exp06b","exp07","exp07b","exp08"]}
    rows=[]
    def add(r,policy,source,kind):
        feasible=bool(r.get("feasible",r.get("incumbent_available",False)))
        rows.append(dict(case=r["case"],grid_limit_kw=r["grid_limit_kw"],controller=policy,source=source,comparison_class=kind,feasible=feasible,objective_eur=r.get("objective_eur") if feasible else None,unserved_mwh=r.get("unserved_mwh"),peak_import_kw=r.get("peak_import_kw",r.get("peak_grid_kw")),terminal_soc_kwh=r.get("terminal_soc_kwh"),flex_fraction=r.get("flex_fraction",0),deadline_hours=r.get("deadline_hours"),max_overdue_kwh=r.get("max_overdue_kwh"),max_room_c=r.get("max_room_c")))
    for r in src["exp04"]["test_results"]:add(r,r["policy"],"exp04","fixed causal")
    for p,label,key,kind in [("exp05","MILP oracle","results","fixed oracle"),("exp05b","MPC","results","fixed causal"),("exp06","Q-learning","selected_test_results","fixed causal"),("exp06b","SAC","selected_test_results","fixed causal")]:
        for r in src[p][key]:add(r,label,p,kind)
    for p,label in [("exp07","Heuristic flexible"),("exp07b","Joint flexible")]:
        for r in src[p]["results"]:
            if r["flex_fraction"]==0:
                if p=="exp07b":add(r,"Joint fixed",p,"fixed causal")
            elif (r["grid_limit_kw"]==600 and r["flex_fraction"]==.3 and r["deadline_hours"]==4) or (r["grid_limit_kw"]==350 and r["flex_fraction"]==.1 and r["deadline_hours"]==2):
                add(r,label,p,"flexible exploratory")
    d=pd.DataFrame(rows);d.to_csv(OUT/"controller_comparison.csv",index=False)
    assert not d.duplicated(["case","grid_limit_kw","controller"]).any()
    seedrows=[]
    for p in ["exp06","exp06b"]:
        a=pd.DataFrame(src[p]["all_seed_test_results"])
        for (case,lim),g in a.groupby(["case","grid_limit_kw"]):
            v=g.loc[g.feasible,"objective_eur"].dropna()
            seedrows.append(dict(algorithm=p,case=case,grid_limit_kw=lim,seeds=len(g),feasible_seeds=len(v),mean_feasible_eur=v.mean(),sd_feasible_eur=v.std(ddof=1),min_feasible_eur=v.min(),max_feasible_eur=v.max(),mean_unserved_mwh=g.unserved_mwh.mean()))
        a.to_csv(OUT/f"{p}_all_seeds.csv",index=False)
    seeds=pd.DataFrame(seedrows);seeds.to_csv(OUT/"rl_seed_statistics.csv",index=False)
    flex=pd.DataFrame(src["exp07b"]["results"]);flex.to_csv(OUT/"joint_ablation.csv",index=False)
    stress=pd.DataFrame(src["exp08"]["results"]);stress.to_csv(OUT/"sensitivity_full.csv",index=False)
    aggregate=[]
    for (lim,policy),g in d.groupby(["grid_limit_kw","controller"]):
        aggregate.append(dict(grid_limit_kw=lim,controller=policy,scenarios=len(g),feasible=int(g.feasible.sum()),total_objective_eur=float(g.objective_eur.sum()) if g.feasible.all() and g.objective_eur.notna().all() else None,total_unserved_mwh=float(g.unserved_mwh.sum()) if g.unserved_mwh.notna().all() else None))
    agg=pd.DataFrame(aggregate);agg.to_csv(OUT/"aggregate_comparison.csv",index=False)
    def clean(df):return json.loads(df.to_json(orient="records"))
    report={"results":clean(d),"aggregate":clean(agg),"seed_statistics":clean(seeds),"source_limitations":{p:s.get("limitations",[]) for p,s in src.items()},"limitations":["All inputs from same workflow execution; RL retraining can change numerical results relative to earlier archives.","No cost assigned to infeasible scenarios; missing values are not zero.","Flexible policies use different workload trajectories; fixed-workload oracle is not a bound for flexible policies.","Flexible configurations chosen retrospectively, identical fractions/deadlines for heuristic and joint comparison; not independent validation.","Seed SD describes training variability conditional on feasible seeds, not independent site or year uncertainty; no significance tests.","Thermal replay assumes requested cooling and IT execution even during electricity shortages; thermal and deadline metrics alone do not prove service delivery."]}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    for name,frame in [("controller_comparison",d),("aggregate_comparison",agg),("rl_seed_statistics",seeds)]:
        (OUT/f"{name}.tex").write_text(frame.to_latex(index=False,na_rep="--",float_format=lambda x:f"{x:.3f}",escape=True))
    plt.rcParams.update({"font.size":8,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False})
    def save(fig,name):
        for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
            kw={"dpi":dpi} if dpi else {}
            if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
            fig.savefig(OUT/f"{name}.{ext}",**kw)
        plt.close(fig)
    for metric,label in [("objective_eur","Feasible objective (EUR)"),("unserved_mwh","Unserved energy (MWh)")]:
        fig,axs=plt.subplots(2,2,figsize=(7.09,6),layout="constrained")
        for ax,(case,g) in zip(axs.flat,d.groupby("case")):
            z=g.pivot(index="controller",columns="grid_limit_kw",values=metric)
            z.plot.barh(ax=ax,legend=False);ax.set(title=case,xlabel=label,ylabel="");ax.grid(axis="x",alpha=.2)
            for i,(_,r) in enumerate(z.iterrows()):
                if r.isna().any():ax.text(.98,i,"N/A",transform=ax.get_yaxis_transform(),ha="right",va="center",fontsize=6)
        axs.flat[0].legend(title="Grid kW",frameon=False)
        save(fig,f"exp09_{metric}")
    fig,axs=plt.subplots(2,2,figsize=(7.09,5),layout="constrained")
    a=pd.DataFrame(src["exp06b"]["all_seed_test_results"])
    for ax,(case,g) in zip(axs.flat,a.groupby("case")):
        for i,lim in enumerate([350,600]):
            z=g[(g.grid_limit_kw==lim)&g.feasible]
            ax.scatter(np.full(len(z),i)+np.linspace(-.08,.08,len(z)),z.objective_eur/1000,label=f"{len(z)}/5 feasible")
        ax.set(title=case,xticks=[0,1],xticklabels=["350 kW","600 kW"],ylabel="Feasible cost (kEUR)");ax.legend(frameon=False,fontsize=7)
    save(fig,"exp09_sac_seeds")
    (OUT/"figure_captions.md").write_text("# Figure captions\n\n- Controller objective: feasible import cost plus DC discharge wear over 73 days; missing bars denote unavailable or infeasible objectives. Flexible policies are exploratory; fixed MILP uses perfect foresight.\n- Unserved energy: same configurations, no economic ranking of infeasible schedules.\n- SAC seeds: each point is one feasible training seed; counts include infeasible seeds in denominator.\n")
if __name__=="__main__":main()
