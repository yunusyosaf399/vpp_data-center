"""EXP11c: frozen-controller robustness across predeclared new synthetic workloads."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp04 import CFG,DT,VAL
from experiments.exp03 import pv_profile
from experiments.exp02c import thermal_step
from scripts.exp11b import evaluate,POLICIES,FLEX
from scripts.exp11a import save,RUN,SOURCE

SEEDS=(2026120601,2026120602,2026120603)
PROFILES=("synchronized","staggered_correlated_idle")
DAYS=28
HISTORY=672
CAPACITY=440.
SELECTED="day_ramp_high"
CONTROLLERS=("day_cost",SELECTED)
# Fixed policy and capacity inherited from EXP11b, not tuned here.

def workload(ix,lib,hardware,mix,seed,profile):
    """Fresh empirical-session resampling, not actual job arrivals.
    Common type draws across hardware for the same mix/seed/profile.
    """
    if profile not in PROFILES or hardware not in ("H100","B200") or mix not in (.25,.75):raise ValueError("Scenario")
    local=ix.tz_convert("Europe/Berlin")
    n=len(ix);nodes=64;step=np.arange(n)[:,None]
    rng=np.random.default_rng(np.random.SeedSequence([seed,int(mix*100),0]))
    h_rng=np.random.default_rng(np.random.SeedSequence([seed,int(mix*100),100 if hardware=="H100" else 200]))
    phase=np.zeros(nodes,dtype=int) if profile=="synchronized" else rng.integers(0,4,nodes)
    group=(step+phase[None,:])//4
    groups=int(group.max())+1
    independent=rng.random((groups,nodes))<mix
    if profile=="staggered_correlated_idle":
        common=rng.random(groups)<mix
        shared=rng.random((groups,nodes))<.35
        independent=np.where(shared,common[:,None],independent)
    a=lib[(lib.hardware==hardware)&lib.task.str.contains("LLM")].replay_energy_kwh.to_numpy(float)/DT
    b=lib[(lib.hardware==hardware)&lib.task.str.contains("Diffusion")].replay_energy_kwh.to_numpy(float)/DT
    if min(len(a),len(b))<2:raise ValueError("Missing sessions")
    draw=np.where(independent,h_rng.choice(a,(groups,nodes)),h_rng.choice(b,(groups,nodes)))
    selected=draw[group,np.arange(nodes)[None,:]]
    # 32 continuously active nodes; remaining 32 follow local weekday hours.
    # Shift the optional nodes' activation boundaries by 0–45 min in staggered profile.
    minutes=np.asarray(local.hour)*60+np.asarray(local.minute)
    active=(np.asarray(local.dayofweek)[:,None]<5)&(minutes[:,None]>=480+15*phase)&(minutes[:,None]<1080+15*phase)
    active[:,:32]=True
    idle=0. if profile=="synchronized" else .10*float(np.median(np.r_[a,b]))
    gpu=np.where(active,selected,idle).sum(axis=1)
    return 1.3*gpu,active.sum(axis=1),float(idle)

def series(ix,it,price,ambient,cop,pv):
    # Warm up reference thermal state on the same new workload before evaluation.
    temp=24.;start=[];facility=[]
    for p,a,c in zip(it,ambient,cop):
        start.append(temp);temp,q,*_=thermal_step(temp,a,p,40.,2.,600.,24.)
        facility.append(1.05*p+q/c)
    return {"ix":ix,"it":it,"price":price,"ambient":ambient,"cop":cop,"pv":pv,
            "room":np.asarray(start),"facility":np.asarray(facility),
            "days":ix.tz_convert("Europe/Berlin").strftime("%Y-%m-%d").to_numpy()}

def comparisons(rows):
    d=pd.DataFrame(rows)
    keys=["seed","profile","case","grid_limit_kw","flex_fraction","deadline_hours"]
    base=d[d.policy=="day_cost"].set_index(keys)
    fixed=d[(d.policy=="day_cost")&(d.flex_fraction==0)].set_index(keys[:4])
    pairs=[]
    for r in d[d.policy==SELECTED].itertuples():
        for label,b in (("matched_flex_cost_only",base.loc[tuple(getattr(r,k) for k in keys)]),
                        ("fixed_it_cost_only",fixed.loc[tuple(getattr(r,k) for k in keys[:4])])):
            eligible=bool(r.feasible and b.feasible)
            pairs.append({**{k:getattr(r,k) for k in keys},"reference":label,"both_feasible":eligible,
                "baseline_feasible":bool(b.feasible),"ramp_aware_feasible":bool(r.feasible),
                "cost_delta_pct":float(100*(r.objective_eur-b.objective_eur)/b.objective_eur) if eligible and abs(b.objective_eur)>1e-8 else None,
                "ramp_delta_pct":float(100*(r.p95_abs_ramp_kw_h-b.p95_abs_ramp_kw_h)/b.p95_abs_ramp_kw_h) if eligible and b.p95_abs_ramp_kw_h>1e-8 else None,
                "unserved_delta_mwh":float(r.unserved_mwh-b.unserved_mwh)})
    return pairs

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--archive",type=Path,required=True);ap.add_argument("--selection",type=Path,required=True);ap.add_argument("--out",type=Path,required=True);a=ap.parse_args();out=a.out;out.mkdir(parents=True,exist_ok=True)
    mf=json.loads((a.archive/"manifest.json").read_text())
    assert mf["workflow_run_id"]=="47480627524" and mf["source_commit"]=="9efc097165f3909cae6055bc184035b26b9d73ed"
    verified=[]
    for name in ("exp02c/thermal_timeseries.csv.gz","exp02b/session_energy_audit.csv"):
        e=next(r for r in mf["files"] if r["path"]==name);f=a.archive/name
        assert hashlib.sha256(f.read_bytes()).hexdigest()==e["sha256"] and f.stat().st_size==e["bytes"]
        verified.append(e)
    sm=json.loads((a.selection/"manifest.json").read_text())
    assert sm["workflow_run_id"]=="47619719920" and sm["source_commit"]=="d2438837765150450f7e39a23da313716e82c113"
    e=next(r for r in sm["files"] if r["path"]=="validation_selection.json")
    raw=(a.selection/"validation_selection.json").read_bytes();assert hashlib.sha256(raw).hexdigest()==e["sha256"] and len(raw)==e["bytes"]
    chosen=json.loads(raw)
    assert chosen["selected"]==SELECTED and chosen["it_capacity_kw"]==CAPACITY and chosen["policies"]==POLICIES
    lib=pd.read_csv(a.archive/"exp02b/session_energy_audit.csv");assert len(lib)==32
    d=pd.read_csv(a.archive/"exp02c/thermal_timeseries.csv.gz");d=d[(d.thermal_scenario=="reference")&(d.case=="H100_llm25")].sort_values("utc_start").reset_index(drop=True)
    # Predeclared first 28 days of the old evaluation, with 7 days history.
    # Market series reused; independent workload draws only.
    d=d.iloc[VAL-HISTORY:VAL+DAYS*96].reset_index(drop=True)
    ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True));assert len(ix)==HISTORY+DAYS*96 and (np.diff(ix.asi8)==900*10**9).all()
    p=d.price_eur_mwh.to_numpy(float);amb=d.ambient_synthetic_c.to_numpy(float);cop=d.cop_assumed.to_numpy(float)
    pv=pv_profile(ix,CFG["pv_kwp"]);rows=[];inputs=[]
    for seed in SEEDS:
        for profile in PROFILES:
            for hardware in ("H100","B200"):
                for mix in (.25,.75):
                    case=f"{hardware}_llm{int(mix*100)}";it,active,idle=workload(ix,lib,hardware,mix,seed,profile)
                    s=series(ix,it,p,amb,cop,pv)
                    inputs.append(dict(seed=seed,profile=profile,case=case,mean_it_kw=float(it[HISTORY:].mean()),max_it_kw=float(it[HISTORY:].max()),it_mwh=float(it[HISTORY:].sum()*DT/1000),p95_it_ramp_kw_h=float(np.quantile(np.abs(np.diff(it[HISTORY:]))/DT,.95)),idle_gpu_proxy_kw_per_node=idle,mean_active_nodes=float(active[HISTORY:].mean())))
                    for lim in (350.,600.):
                        frames=[]
                        for frac,h in FLEX:
                            for policy in CONTROLLERS:
                                r,f=evaluate(s,HISTORY,len(ix),dict(CFG,grid_import_kw=lim),CAPACITY,frac,h,POLICIES[policy])
                                r.update(seed=seed,profile=profile,case=case,grid_limit_kw=lim,flex_fraction=frac,deadline_hours=h,policy=policy)
                                rows.append(r);f["seed"]=seed;f["profile"]=profile;f["case"]=case;f["grid_limit_kw"]=lim;f["flex_fraction"]=frac;f["deadline_hours"]=h;f["policy"]=policy
                                frames.append(f)
                        pd.concat(frames,ignore_index=True).to_csv(out/f"ts_{seed}_{profile}_{case}_{int(lim)}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
                    pd.json_normalize(rows).to_csv(out/"robustness_summary.csv",index=False)
                    print("Completed",seed,profile,case,flush=True)
    assert len(rows)==288 and len(inputs)==24
    pairs=comparisons(rows);assert len(pairs)==288
    pd.DataFrame(inputs).to_csv(out/"workload_realizations.csv",index=False);pd.DataFrame(pairs).to_csv(out/"matched_pairs.csv",index=False)
    report={"frozen_run":RUN,"frozen_archive_commit":SOURCE,"selection_run":"47619719920-1","verified_inputs":verified,"selection_sha256":e["sha256"],"seeds":list(SEEDS),"profiles":list(PROFILES),"evaluation_days":DAYS,"evaluation_first":str(ix[HISTORY]),"evaluation_last":str(ix[-1]),"history_intervals":HISTORY,"selected_policy":SELECTED,"it_capacity_kw":CAPACITY,"scenarios":len(rows),"workloads":inputs,"results":rows,"pairs":pairs,"limitations":["New synthetic workload seeds only; same empirical session library and previously inspected market period. No independent measured facility, weather, job or market validation. No inferential statistics from shared market chronology.","Predeclared first 28 days of original 73-day evaluation; 7-day history. Common final 24-hour battery drain is proportionally more influential than in full test. No retuning of policy or 440 kW capacity.","Staggered/correlated/idle profile is a bundled engineering sensitivity: phase offsets, 35% shared-type draw probability, and idle GPU proxy 10% of median session power. Cannot attribute differences to individual factors. All workload realizations and controllers retained, including infeasible ones.","Synthetic ambient/PV and linear wear unchanged; workload energy not actual completed jobs. Results under shortages conditional on requested execution. Costs and ramp deltas only for jointly feasible pairs."]}
    (out/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    plt.rcParams.update({"font.size":9,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False})
    df=pd.DataFrame(pairs);fig,axs=plt.subplots(1,2,figsize=(7.09,3.4),layout="constrained")
    for ax,prof in zip(axs,PROFILES):
        g=df[(df.profile==prof)&(df.grid_limit_kw==600)&(df.flex_fraction==.3)&df.both_feasible]
        for ref,color,marker in (("matched_flex_cost_only","#0072B2","o"),("fixed_it_cost_only","#009E73","D")):
            q=g[g.reference==ref];ax.scatter(q.ramp_delta_pct,q.cost_delta_pct,c=color,marker=marker,s=22,alpha=.8,label=ref.replace("_"," "))
        ax.axhline(0,color=".5",lw=.7);ax.axvline(0,color=".5",lw=.7);ax.set(title=prof.replace("_"," "),xlabel="P95 ramp change (%)",ylabel="Cost change (%)");ax.grid(alpha=.15)
    axs[0].legend(frameon=False,fontsize=7);save(fig,out,"exp11c_robust_tradeoff")
    df=pd.DataFrame(rows);fig,axs=plt.subplots(1,2,figsize=(7.09,3.4),layout="constrained")
    for ax,lim in zip(axs,(350.,600.)):
        for j,pol in enumerate(CONTROLLERS):
            v=df[(df.grid_limit_kw==lim)&(df.policy==pol)].groupby("flex_fraction").feasible.sum().reindex([0.,.1,.3])
            ax.bar(np.arange(3)+(j-.5)*.34,v,.34,label=pol.replace("_"," "),color=[".5","#0072B2"][j])
        ax.set(title=f"{lim:g} kW",xticks=np.arange(3),xticklabels=["0%","10%/2h","30%/4h"],ylabel="Feasible cases out of 24",ylim=(0,26));ax.grid(axis="y",alpha=.15)
    axs[0].legend(frameon=False,fontsize=7);save(fig,out,"exp11c_feasibility")
    return 0
if __name__=="__main__":raise SystemExit(main())
