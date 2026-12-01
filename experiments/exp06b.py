"""EXP06b: shared, continuous-action SAC with causal historical features."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import gymnasium as gym
from gymnasium import spaces
import torch
from stable_baselines3 import SAC
from stable_baselines3.common.callbacks import BaseCallback
from experiments.exp01 import ROOT
from experiments.exp03 import pv_profile
from experiments.exp04 import CFG,DT,WEAR,TRAIN,VAL,TOTAL
from experiments.exp05b import project
from experiments.exp06 import rank
OUT=ROOT/"results"/"exp06b"
SEEDS=(17,41,83,109,137)
STEPS=150000
WINDOW=14*96
LOOKBACK=672
SHORTAGE=10000.
TERMINAL=2.
N_OBS=16

def lag_features(ix,load,pv,price,limit):
    """No future realized data. Historical windows end before their issue time."""
    load,pv,price=(np.asarray(a,float) for a in (load,pv,price))
    n=len(load)
    # First week uses only observed values until sufficient history exists.
    prior=price.copy();pmin=price.copy();pmax=price.copy();pmean=price.copy()
    lmax=load.copy();lmean=load.copy()
    if n>96:
        w=np.lib.stride_tricks.sliding_window_view(price,96)[:n-96]
        prior[96:]=w[:,0];pmin[96:]=w.min(axis=1);pmax[96:]=w.max(axis=1);pmean[96:]=w.mean(axis=1)
    if n>LOOKBACK:
        # Demand at same quarter-hour last week and subsequent 24 h of that historical week.
        w=np.lib.stride_tricks.sliding_window_view(load,96)[:n-LOOKBACK]
        lmax[LOOKBACK:]=w.max(axis=1);lmean[LOOKBACK:]=w.mean(axis=1)
    hour=np.asarray(ix.hour)+np.asarray(ix.minute)/60
    day=np.asarray(ix.dayofweek)
    z=np.column_stack([load/600,pv/500,(load-pv)/limit,price/150,prior/150,
        (price-prior)/150,pmin/150,pmax/150,pmean/150,lmean/600,lmax/600,
        np.sin(2*np.pi*hour/24),np.cos(2*np.pi*hour/24),np.broadcast_to(limit, (n,))/600])
    if not np.isfinite(z).all():raise ValueError("Nonfinite observation")
    return np.clip(z,-10,10).astype(np.float32)

def observation(features,soc,terminal,cfg):
    lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"]
    return np.concatenate([features,np.array([(soc-lo)/(hi-lo),float(terminal)],dtype=np.float32)]).astype(np.float32)

def action_step(load,pv,price,soc,cfg,action,terminal,last=False):
    a=float(np.clip(action,-1,1))
    u=a*cfg["battery_kw"] if not terminal else 0.
    nxt,ch,dis,imp,curt,unmet,res,loss=project(load,pv,soc,cfg,max(0.,u),max(0.,-u),terminal)
    ec=cfg["eta_charge"];ed=cfg["eta_discharge"];lo=cfg["min_soc"]*cfg["battery_kwh"];hi=cfg["max_soc"]*cfg["battery_kwh"]
    tol=1e-6
    if not np.isfinite([nxt,ch,dis,imp,curt,unmet,res,loss]).all() or abs(res)>tol or abs(nxt-soc-DT*(ec*ch-dis/ed))>tol or nxt<lo-tol or nxt>hi+tol or min(ch,dis,imp,curt,unmet)<-tol or max(ch,dis)>cfg["battery_kw"]+tol or imp>cfg["grid_import_kw"]+tol or (ch>tol and dis>tol) or (imp>tol and curt>tol):raise AssertionError("Invalid physical action")
    cost=imp*DT*price/1000;wear=WEAR*dis*DT/ed/1000
    penalty=SHORTAGE*unmet*DT/1000+(TERMINAL*abs(nxt-lo) if last else 0.)
    # Normalize rewards for neural optimization, not reported economics.
    return nxt,{"soc_start_kwh":soc,"soc_end_kwh":nxt,"charge_kw":ch,"discharge_kw":dis,"grid_import_kw":imp,"curtailment_kw":curt,"unserved_kw":unmet,"bus_residual_kw":res,"battery_loss_kwh":loss,"request_kw":u,"import_cost_eur":cost,"wear_cost_eur":wear,"penalty_eur":penalty},-(cost+wear+penalty)/10

class VPPEnv(gym.Env):
    """Training episodes sample only the supplied training prefix."""
    metadata={"render_modes":[]}
    def __init__(self,series,window=WINDOW):
        super().__init__()
        self.series=series;self.window=window
        if not series or any(len(d["load"])!=TRAIN for d in series):raise ValueError("Training prefix only")
        if not 96<window<=TRAIN-LOOKBACK:raise ValueError("Invalid episode length")
        self.action_space=spaces.Box(-1,1,shape=(1,),dtype=np.float32)
        self.observation_space=spaces.Box(-10,10,shape=(N_OBS,),dtype=np.float32)
    def reset(self,seed=None,options=None):
        super().reset(seed=seed)
        self.d=self.series[int(self.np_random.integers(len(self.series)))]
        self.start=int(self.np_random.integers(LOOKBACK,TRAIN-self.window+1))
        self.t=0;self.soc=self.d["cfg"]["min_soc"]*self.d["cfg"]["battery_kwh"]
        self.cost=self.wear=self.short=self.penalty=0.
        return self.obs(),{}
    def obs(self):
        return observation(self.d["features"][self.start+self.t],self.soc,self.t>=self.window-96,self.d["cfg"])
    def step(self,action):
        i=self.start+self.t;d=self.d;term=self.t>=self.window-96;last=self.t==self.window-1
        self.soc,row,reward=action_step(d["load"][i],d["pv"][i],d["price"][i],self.soc,d["cfg"],float(action[0]),term,last)
        self.cost+=row["import_cost_eur"];self.wear+=row["wear_cost_eur"];self.short+=row["unserved_kw"]*DT/1000;self.penalty+=row["penalty_eur"]
        self.t+=1
        info={}
        if last:
            info["metrics"]={"case":d["case"],"grid_limit_kw":d["cfg"]["grid_import_kw"],"start_index":self.start,"episode_intervals":self.window,"import_cost_eur":self.cost,"wear_cost_eur":self.wear,"unserved_mwh":self.short,"penalty_eur":self.penalty,"terminal_soc_kwh":self.soc}
        return np.zeros(N_OBS,dtype=np.float32) if last else self.obs(),float(reward),last,False,info

class History(BaseCallback):
    def __init__(self,seed):
        super().__init__();self.seed=seed;self.rows=[]
    def _on_step(self):
        for info in self.locals.get("infos",[]):
            if "metrics" in info:self.rows.append({"seed":self.seed,"training_steps":int(self.num_timesteps),**info["metrics"]})
        return True

def evaluate(model,d,a,b,keep=False):
    cfg=d["cfg"];lo=cfg["min_soc"]*cfg["battery_kwh"];soc=lo;n=b-a
    rows=[];cost=wear=short=dc=loss=imp=curt=0.;peak=0.;affected=overrides=0;maxres=0.
    for j,i in enumerate(range(a,b)):
        term=j>=n-96
        obs=observation(d["features"][i],soc,term,cfg)
        action=0. if term else float(model.predict(obs,deterministic=True)[0][0])
        soc,row,_=action_step(d["load"][i],d["pv"][i],d["price"][i],soc,cfg,action,term,j==n-1)
        if keep:rows.append(row)
        cost+=row["import_cost_eur"];wear+=row["wear_cost_eur"];short+=row["unserved_kw"]*DT/1000
        dc+=row["discharge_kw"]*DT/cfg["eta_discharge"];loss+=row["battery_loss_kwh"];imp+=row["grid_import_kw"]*DT;curt+=row["curtailment_kw"]*DT
        peak=max(peak,row["grid_import_kw"]);affected+=int(row["unserved_kw"]>1e-6);maxres=max(maxres,abs(row["bus_residual_kw"]))
        overrides+=int(not term and abs(row["charge_kw"]-row["discharge_kw"]-row["request_kw"])>1e-6)
    res=float((d["pv"][a:b].sum()-d["load"][a:b].sum())*DT+imp-curt+short*1000-loss-(soc-lo))
    if abs(res)>1e-5:raise AssertionError("Horizon energy balance")
    eq=bool(abs(soc-lo)<=1e-6);feasible=bool(affected==0 and eq)
    s={"case":d["case"],"grid_limit_kw":cfg["grid_import_kw"],"intervals":n,"feasible":feasible,"terminal_soc_equal":eq,"terminal_soc_kwh":float(soc),"unserved_mwh":float(short),"unserved_intervals":affected,"raw_import_plus_wear_eur":float(cost+wear),"objective_eur":float(cost+wear) if feasible else None,"import_cost_eur":float(cost) if feasible else None,"wear_cost_eur":float(wear) if feasible else None,"grid_import_mwh":float(imp/1000),"peak_import_kw":float(peak),"equivalent_full_cycles":float(dc/cfg["battery_kwh"]),"curtailed_mwh":float(curt/1000),"battery_loss_mwh":float(loss/1000),"projected_intervals":overrides,"max_bus_residual_kw":float(maxres),"horizon_balance_residual_kwh":res}
    f=None
    if keep:
        f=pd.DataFrame(rows);f.insert(0,"utc_start",d["ix"][a:b]);f["case"]=d["case"];f["grid_limit_kw"]=cfg["grid_import_kw"];f["facility_kw"]=d["load"][a:b];f["pv_available_kw"]=d["pv"][a:b];f["price_eur_mwh"]=d["price"][a:b]
    return s,f

def save(fig,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    thermal=pd.read_csv(ROOT/"results"/"exp02c"/"thermal_timeseries.csv.gz")
    thermal=thermal[thermal.thermal_scenario=="reference"]
    series=[]
    for case,d in thermal.groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
        if len(ix)!=TOTAL or not (np.diff(ix.asi8)==900*10**9).all():raise ValueError("Invalid time grid")
        load=d.facility_kw_modeled.to_numpy(float);price=d.price_eur_mwh.to_numpy(float);pv=pv_profile(ix,CFG["pv_kwp"])
        if not np.isfinite(np.column_stack([load,price,pv])).all() or (load<0).any() or np.maximum(d.room_start_c,d.room_end_c).max()>27+1e-7:raise ValueError("Invalid input")
        for lim in (600.,350.):
            series.append({"case":str(case),"cfg":dict(CFG,grid_import_kw=lim),"ix":ix,"load":load,"pv":pv,"price":price,"features":lag_features(ix,load,pv,price,lim)})
    training=[{**d,**{k:d[k][:TRAIN].copy() for k in ("load","pv","price","features")},"ix":d["ix"][:TRAIN]} for d in series]
    models={};validation=[];logs=[]
    for seed in SEEDS:
        env=VPPEnv(training);hist=History(seed)
        model=SAC("MlpPolicy",env,learning_rate=3e-4,buffer_size=150000,learning_starts=2000,batch_size=128,tau=.005,gamma=.995,train_freq=4,gradient_steps=1,ent_coef="auto",policy_kwargs={"net_arch":[128,128]},device="cpu",seed=seed,verbose=0)
        model.learn(total_timesteps=STEPS,callback=hist)
        model.save(OUT/f"sac_seed{seed}.zip");models[seed]=model;logs.extend(hist.rows)
        for d in series:
            s,_=evaluate(model,d,TRAIN,VAL);s["seed"]=seed;validation.append(s)
        print(f"Finished SAC seed {seed}, {model.num_timesteps} transitions",flush=True)
    # Freeze all selections before running any test.
    chosen={}
    for d in series:
        key=(d["case"],d["cfg"]["grid_import_kw"]);v=[s for s in validation if (s["case"],s["grid_limit_kw"])==key]
        chosen[key]=min(v,key=lambda s:rank(s,s["seed"]))["seed"]
    rule=pd.read_csv(ROOT/"results"/"exp04"/"test_summary.csv")
    mpc=pd.read_csv(ROOT/"results"/"exp05b"/"mpc_summary.csv")
    oracle=pd.read_csv(ROOT/"results"/"exp05"/"optimization_summary.csv")
    qlearn=pd.read_csv(ROOT/"results"/"exp06"/"selected_test_summary.csv")
    results=[];selected=[];frames=[]
    for d in series:
        case=d["case"];lim=d["cfg"]["grid_import_kw"];key=(case,lim)
        b=rule[(rule.case==case)&(rule.grid_limit_kw==lim)&(rule.policy=="price_rule")].iloc[0]
        m=mpc[(mpc.case==case)&(mpc.grid_limit_kw==lim)].iloc[0]
        o=oracle[(oracle.case==case)&(oracle.grid_limit_kw==lim)].iloc[0]
        q=qlearn[(qlearn.case==case)&(qlearn.grid_limit_kw==lim)].iloc[0]
        for seed,model in models.items():
            s,f=evaluate(model,d,VAL,TOTAL,keep=True)
            s.update(seed=seed,selected_by_validation=seed==chosen[key],rule_objective_eur=float(b.objective_eur) if b.feasible else None,mpc_objective_eur=float(m.objective_eur) if m.feasible else None,q_objective_eur=float(q.objective_eur) if q.feasible else None,oracle_objective_eur=float(o.objective_eur) if o.incumbent_available else None,rule_unserved_mwh=float(b.unserved_mwh),mpc_unserved_mwh=float(m.unserved_mwh),q_unserved_mwh=float(q.unserved_mwh))
            if s["feasible"] and o.incumbent_available and s["objective_eur"]<float(o.dual_bound_eur)-.01:raise AssertionError("SAC below oracle lower bound")
            results.append(s)
            if s["selected_by_validation"]:selected.append(s);print(json.dumps(s,allow_nan=False),flush=True)
            f["seed"]=seed;f["selected_by_validation"]=s["selected_by_validation"];frames.append(f)
    summary=pd.DataFrame(selected);all_s=pd.DataFrame(results);full=pd.concat(frames,ignore_index=True);tr=pd.DataFrame(logs)
    summary.to_csv(OUT/"selected_test_summary.csv",index=False);all_s.to_csv(OUT/"all_seed_test_summary.csv",index=False)
    pd.DataFrame(validation).to_csv(OUT/"validation_seed_summary.csv",index=False);tr.to_csv(OUT/"training_log.csv",index=False)
    for (lim,seed),g in full.groupby(["grid_limit_kw","seed"]):
        g.to_csv(OUT/f"sac_timeseries_grid{int(lim)}_seed{seed}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    report={"algorithm":"Soft Actor-Critic (Stable-Baselines3 2.6.0)","seed_count":len(SEEDS),"seeds":list(SEEDS),"steps_per_seed":STEPS,"training_episode_intervals":WINDOW,"observation_count":N_OBS,"shared_across_scenarios":True,"reward_scale":10,"shortage_penalty_eur_mwh":SHORTAGE,"terminal_penalty_eur_kwh":TERMINAL,"selected_test_results":selected,"all_seed_test_results":results,"limitations":["Five shared policies trained across eight configurations with randomly sampled 14-day windows entirely within training prefix. Only chronological validation selects seed per configuration; all test seeds reported.","Current measurements and past-day price summaries, previous-week demand summaries, deterministic PV current value, UTC time, grid limit and SOC. No future realized test inputs. Features fixed engineering scales, no test normalization.","Same physical projection, wear objective and final 24-hour charge prohibition/discharge rule as preceding controllers. Infeasible cases excluded from economic comparisons.","SAC introduced after EXP06 test results were examined; the reused 73-day holdout is a comparative benchmark, not an untouched external confirmation of the redesigned method. No claim of independent generalization.","Synthetic workload/thermal/PV, fixed IT demand, no calibrated wear or job scheduling. Training penalties illustrative; algorithm does not guarantee service or superior cost."]}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    cases=sorted(summary.case.unique());x=np.arange(len(cases));labels=[c.replace("_llm","\nLLM ")+"%" for c in cases]
    v=summary[summary.grid_limit_kw==600].set_index("case").loc[cases]
    fig,ax=plt.subplots(figsize=(7.09,3.3),layout="constrained")
    cols=[("rule_objective_eur","Price rule","#D55E00"),("mpc_objective_eur","MPC","#0072B2"),("q_objective_eur","Q-learning","#CC79A7"),("objective_eur","SAC","#E69F00"),("oracle_objective_eur","MILP oracle","#009E73")]
    for i,(col,label,color) in enumerate(cols):
        vals=pd.to_numeric(v[col],errors="coerce").to_numpy(float)/1000
        ax.bar(x+(i-2)*.16,vals,.16,label=label,color=color)
        if col=="objective_eur":
            for j,y in enumerate(vals):
                if not np.isfinite(y):ax.text(x[j]+.16,0,"N/A",rotation=90,ha="center",va="bottom",fontsize=7)
    ax.set(xticks=x,xticklabels=labels,ylabel="73-day energy + wear cost (kEUR)")
    ax.legend(frameon=False,ncol=5,fontsize=7,loc="upper center",bbox_to_anchor=(.5,1.15));ax.grid(axis="y",alpha=.15);save(fig,"exp06b_cost_comparison")
    fig,ax=plt.subplots(figsize=(7.09,3.1),layout="constrained")
    # Randomized workloads make raw training returns noncomparable; plot per-episode penalty/cost with rolling smoothing, descriptive only.
    for seed,g in tr.groupby("seed"):
        y=(g.import_cost_eur+g.wear_cost_eur+g.penalty_eur)/1000
        ax.plot(g.training_steps,y.rolling(10,min_periods=1).mean(),label=str(seed),lw=.9)
    ax.set(xlabel="Training transitions",ylabel="Rolling 10-episode penalized cost (kEUR)",title="Mixed training scenarios (descriptive)")
    ax.legend(title="Seed",frameon=False,ncol=5,fontsize=7);ax.grid(alpha=.15);save(fig,"exp06b_training_history")
    fig,ax=plt.subplots(figsize=(7.09,3.1),layout="constrained")
    v=summary[summary.grid_limit_kw==350].set_index("case").loc[cases]
    for i,(col,label,color) in enumerate([("rule_unserved_mwh","Price rule","#D55E00"),("mpc_unserved_mwh","MPC","#0072B2"),("q_unserved_mwh","Q-learning","#CC79A7"),("unserved_mwh","SAC","#E69F00")]):
        ax.bar(x+(i-1.5)*.2,v[col],.2,label=label,color=color)
    ax.set(xticks=x,xticklabels=labels,ylabel="Unserved test demand (MWh)")
    ax.legend(frameon=False,ncol=4,fontsize=8);ax.grid(axis="y",alpha=.15);save(fig,"exp06b_grid_reliability")
    fig,ax=plt.subplots(figsize=(7.09,3.3),layout="constrained")
    for j,case in enumerate(cases):
        g=all_s[(all_s.case==case)&(all_s.grid_limit_kw==600)]
        vals=pd.to_numeric(g.objective_eur,errors="coerce").to_numpy(float)/1000
        ax.scatter(j+np.linspace(-.12,.12,len(g)),vals,color="#E69F00",s=20)
        a=g[g.selected_by_validation];ax.scatter([j],pd.to_numeric(a.objective_eur,errors="coerce")/1000,marker="D",facecolors="none",edgecolors=".2",s=60)
        ax.text(j,.02,f"{int(g.feasible.sum())}/5 feasible",transform=ax.get_xaxis_transform(),ha="center",fontsize=7)
    ax.set(xticks=x,xticklabels=labels,ylabel="73-day energy + wear cost (kEUR)",title="All seeds; diamond = validation-selected policy")
    ax.grid(axis="y",alpha=.15);save(fig,"exp06b_seed_variability")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
