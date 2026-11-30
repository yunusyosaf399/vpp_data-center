"""EXP06: reproducible tabular Q-learning benchmark with physical action projection."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
from experiments.exp03 import pv_profile
from experiments.exp04 import CFG,DT,WEAR,TRAIN,VAL,TOTAL
from experiments.exp05b import project
OUT=ROOT/"results"/"exp06"
SEEDS=(17,41,83)
EPISODES=12
ALPHA=.12
GAMMA=.995
SHORTAGE=10000. # EUR/MWh, training-only penalty
TERMINAL=2. # EUR/kWh above initial inventory, training only
ACTIONS=np.array([0.,125.,-125.,250.,-250.]) # positive charge; negative discharge
N_STATES=4*6*7*3*2*9

def features(ix,load,pv,price,price_edges,limit):
    """Only current observations and prior-day price; no future inputs."""
    prev=np.r_[price[:min(96,len(price))],price[:-96]] if len(price)>96 else price.copy()
    p=np.searchsorted(price_edges,price,side="right")
    net=np.searchsorted([-.5,0,.25,.5,.75,1.],(load-pv)/limit,side="right")
    trend=np.searchsorted([-30.,30.],price-prev,side="right")
    hour=np.asarray(ix.hour)//6
    return (((hour*6+p)*7+net)*3+trend).astype(np.int32)

def state(exog,soc,terminal,lo,hi):
    b=max(0,min(8,int((soc-lo)/(hi-lo)*8+1e-9)))
    return (int(exog)*2+int(terminal))*9+b

def rollout(load,pv,price,exog,cfg,q,training=False,rng=None,epsilon=0.,keep=False):
    n=len(load);lo=cfg["battery_kwh"]*cfg["min_soc"];hi=cfg["battery_kwh"]*cfg["max_soc"]
    soc=lo;ed=cfg["eta_discharge"];ec=cfg["eta_charge"]
    flows=np.empty((n,9)) if keep else None
    costs=wears=short=reward_sum=0.;peak=0.;unserved_intervals=0;maxres=0.;total_loss=0.;total_imp=0.;total_curt=0.;dc=0.;safety_overrides=0
    for t in range(n):
        terminal=t>=n-96
        s=state(exog[t],soc,terminal,lo,hi)
        if terminal:a=0
        elif training and rng.random()<epsilon:a=int(rng.integers(len(ACTIONS)))
        elif training:
            vals=q[s];ties=np.flatnonzero(vals==vals.max());a=int(ties[rng.integers(len(ties))])
        else:a=int(np.argmax(q[s]))
        u=ACTIONS[a];req_c=max(0.,u);req_d=max(0.,-u)
        nxt,ch,dis,imp,curt,unmet,res,loss=project(load[t],pv[t],soc,cfg,req_c,req_d,terminal)
        if not terminal and (abs(ch-req_c)>1e-7 or abs(dis-req_d)>1e-7):safety_overrides+=1
        cost=imp*DT*price[t]/1000;wear=WEAR*dis*DT/ed/1000
        penalty=SHORTAGE*unmet*DT/1000
        r=-cost-wear-penalty
        if t==n-1:r-=TERMINAL*abs(nxt-lo)
        if training:
            if t==n-1:target=r
            else:
                sn=state(exog[t+1],nxt,t+1>=n-96,lo,hi)
                target=r+GAMMA*(q[sn,0] if t+1>=n-96 else q[sn].max())
            q[s,a]+=ALPHA*(target-q[s,a])
        if keep:flows[t]=[soc,nxt,ch,dis,imp,curt,unmet,res,u]
        if abs(res)>1e-6 or abs(nxt-soc-DT*(ec*ch-dis/ed))>1e-6 or nxt<lo-1e-6 or nxt>hi+1e-6 or min(ch,dis,imp,curt,unmet)<-1e-7 or max(ch,dis)>cfg["battery_kw"]+1e-6 or imp>cfg["grid_import_kw"]+1e-6 or (ch>1e-6 and dis>1e-6) or (imp>1e-6 and curt>1e-6):
            raise AssertionError("Invalid projected action")
        soc=nxt;costs+=cost;wears+=wear;short+=unmet*DT/1000;reward_sum+=r
        peak=max(peak,imp);unserved_intervals+=int(unmet>1e-6);maxres=max(maxres,abs(res))
        total_loss+=loss;total_imp+=imp*DT;total_curt+=curt*DT;dc+=dis*DT/ed
    balance=float((pv.sum()-load.sum())*DT+total_imp-total_curt+short*1000-total_loss-(soc-lo))
    if abs(balance)>1e-5:raise AssertionError("Horizon balance")
    eq=bool(abs(soc-lo)<=1e-6);feasible=bool(unserved_intervals==0 and eq)
    s={"feasible":feasible,"terminal_soc_equal":eq,"terminal_soc_kwh":float(soc),"unserved_mwh":float(short),"unserved_intervals":unserved_intervals,"raw_import_plus_wear_eur":float(costs+wears),"objective_eur":float(costs+wears) if feasible else None,"import_cost_eur":float(costs) if feasible else None,"wear_cost_eur":float(wears) if feasible else None,"training_reward":float(reward_sum),"peak_import_kw":float(peak),"grid_import_mwh":float(total_imp/1000),"equivalent_full_cycles":float(dc/cfg["battery_kwh"]),"curtailed_mwh":float(total_curt/1000),"battery_loss_mwh":float(total_loss/1000),"max_bus_residual_kw":float(maxres),"horizon_balance_residual_kwh":balance,"projected_intervals":safety_overrides}
    return s,flows

def rank(s,seed):
    return (not s["feasible"],s["unserved_mwh"],abs(s["terminal_soc_kwh"]-100),s["raw_import_plus_wear_eur"],seed)

def save(fig,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    thermal=pd.read_csv(ROOT/"results"/"exp02c"/"thermal_timeseries.csv.gz")
    thermal=thermal[thermal.thermal_scenario=="reference"]
    rule=pd.read_csv(ROOT/"results"/"exp04"/"test_summary.csv")
    mpc=pd.read_csv(ROOT/"results"/"exp05b"/"mpc_summary.csv")
    oracle=pd.read_csv(ROOT/"results"/"exp05"/"optimization_summary.csv")
    all_results=[];selected=[];validation=[];training_log=[];frames=[];params=[]
    for case,d in thermal.groupby("case"):
        d=d.sort_values("utc_start").reset_index(drop=True)
        ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
        if len(ix)!=TOTAL or not (np.diff(ix.asi8)==900*10**9).all():raise ValueError("Invalid time grid")
        load=d.facility_kw_modeled.to_numpy(float);price=d.price_eur_mwh.to_numpy(float);pv=pv_profile(ix,CFG["pv_kwp"])
        if not np.isfinite(np.column_stack([load,price,pv])).all() or (load<0).any() or np.maximum(d.room_start_c,d.room_end_c).max()>27+1e-7:raise ValueError("Invalid input")
        edges=np.quantile(price[:TRAIN],[.1,.25,.5,.75,.9])
        for lim in (600.,350.):
            cfg=dict(CFG,grid_import_kw=lim)
            exog=features(ix,load,pv,price,edges,lim)
            def run_slice(a,b,q,**kw):return rollout(load[a:b],pv[a:b],price[a:b],exog[a:b],cfg,q,**kw)
            qs=[];vals=[]
            for seed in SEEDS:
                q=np.zeros((N_STATES,len(ACTIONS)),dtype=np.float64);rng=np.random.default_rng(seed)
                for ep in range(EPISODES):
                    eps=.8*(.05/.8)**(ep/(EPISODES-1))
                    tr,_=run_slice(0,TRAIN,q,training=True,rng=rng,epsilon=eps)
                    training_log.append({"case":case,"grid_limit_kw":lim,"seed":seed,"episode":ep+1,"epsilon":float(eps),**tr})
                v,_=run_slice(TRAIN,VAL,q)
                v.update(case=case,grid_limit_kw=lim,seed=seed)
                validation.append(v);vals.append(v);qs.append(q)
            chosen=min(range(len(SEEDS)),key=lambda i:rank(vals[i],SEEDS[i]))
            np.savez_compressed(OUT/f"q_tables_{case}_grid{int(lim)}.npz",q=np.stack(qs),seeds=np.array(SEEDS),price_edges=edges,actions_kw=ACTIONS,selected_seed=SEEDS[chosen])
            params.append({"case":case,"grid_limit_kw":lim,"selected_seed":SEEDS[chosen],"price_edges_eur_mwh":edges.tolist()})
            for j,(seed,q) in enumerate(zip(SEEDS,qs)):
                s,f=run_slice(VAL,TOTAL,q,keep=True)
                s.update(case=case,grid_limit_kw=lim,seed=seed,selected_by_validation=bool(j==chosen))
                b=rule[(rule.case==case)&(rule.grid_limit_kw==lim)&(rule.policy=="price_rule")].iloc[0]
                m=mpc[(mpc.case==case)&(mpc.grid_limit_kw==lim)].iloc[0]
                o=oracle[(oracle.case==case)&(oracle.grid_limit_kw==lim)].iloc[0]
                s.update(rule_objective_eur=float(b.objective_eur) if b.feasible else None,mpc_objective_eur=float(m.objective_eur) if m.feasible else None,oracle_objective_eur=float(o.objective_eur) if o.incumbent_available else None,rule_unserved_mwh=float(b.unserved_mwh),mpc_unserved_mwh=float(m.unserved_mwh))
                if s["feasible"] and o.incumbent_available and s["objective_eur"]<float(o.dual_bound_eur)-.01:raise AssertionError("RL below oracle bound")
                s["saving_vs_rule_eur"]=float(b.objective_eur-s["objective_eur"]) if s["feasible"] and b.feasible else None
                s["saving_vs_mpc_eur"]=float(m.objective_eur-s["objective_eur"]) if s["feasible"] and m.feasible else None
                all_results.append(s)
                if j==chosen:selected.append(s);print(json.dumps(s,allow_nan=False),flush=True)
                ff=pd.DataFrame(f,columns=["soc_start_kwh","soc_end_kwh","charge_kw","discharge_kw","grid_import_kw","curtailment_kw","unserved_kw","bus_residual_kw","action_request_kw"])
                ff.insert(0,"utc_start",ix[VAL:]);ff.insert(1,"case",case);ff.insert(2,"grid_limit_kw",lim);ff.insert(3,"seed",seed);ff["selected_by_validation"]=j==chosen
                ff["facility_kw"]=load[VAL:];ff["pv_available_kw"]=pv[VAL:];ff["price_eur_mwh"]=price[VAL:]
                ff["import_cost_eur"]=ff.grid_import_kw*DT*ff.price_eur_mwh/1000;ff["wear_cost_eur"]=WEAR*ff.discharge_kw*DT/cfg["eta_discharge"]/1000
                frames.append(ff)
    summary=pd.DataFrame(selected);all_s=pd.DataFrame(all_results);full=pd.concat(frames,ignore_index=True);tr=pd.DataFrame(training_log)
    summary.to_csv(OUT/"selected_test_summary.csv",index=False);all_s.to_csv(OUT/"all_seed_test_summary.csv",index=False)
    pd.DataFrame(validation).to_csv(OUT/"validation_seed_summary.csv",index=False);tr.to_csv(OUT/"training_log.csv",index=False)
    for lim,g in full.groupby("grid_limit_kw"):
        g.to_csv(OUT/f"rl_timeseries_grid{int(lim)}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    report={"algorithm":"Tabular Q-learning with physical projection","seeds":list(SEEDS),"episodes":EPISODES,"alpha":ALPHA,"gamma":GAMMA,"actions_kw":ACTIONS.tolist(),"state_count":N_STATES,"shortage_penalty_eur_mwh":SHORTAGE,"terminal_penalty_eur_kwh":TERMINAL,"parameters":params,"selected_test_results":selected,"all_seed_test_results":all_results,"limitations":["Fixed discretized state and action space, repeated chronological training trace, three seeds; not deep RL and not evidence of generalization across sites or unseen years.","Price bin edges fitted only on training prices; current net demand, price, previous-day price change, UTC time, SOC and terminal phase. No future realized input. Validation chooses a seed before any test evaluation; all seeds disclosed.","Physical projection prioritizes immediate grid capacity and clips requests; service deficits remain possible. Final 24 h forced discharge into deficit, no charging, same convention as EXP04/05/05b. Economic objective omitted if unserved demand or unequal terminal SOC.","Training reward includes assumed shortage and terminal penalties, not included in economic cost of feasible test runs. Same wear cost, fixed synthetic PV/thermal/load and test window; no job scheduling or calibrated wear.","MPC has persistence forecasts; oracle has perfect foresight. Information advantage must be disclosed; RL is not assumed to outperform either."]}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    cases=sorted(summary.case.unique());x=np.arange(len(cases));labels=[c.replace("_llm","\nLLM ")+"%" for c in cases]
    v=summary[summary.grid_limit_kw==600].set_index("case").loc[cases]
    fig,ax=plt.subplots(figsize=(7.09,3.3),layout="constrained")
    for i,(col,label,color) in enumerate([("rule_objective_eur","Price rule","#D55E00"),("mpc_objective_eur","MPC","#0072B2"),("objective_eur","Q-learning","#CC79A7"),("oracle_objective_eur","MILP oracle","#009E73")]):
        vals=pd.to_numeric(v[col],errors="coerce").to_numpy(float)/1000
        ax.bar(x+(i-1.5)*.2,vals,.2,label=label,color=color)
        if col=="objective_eur":
            for j,y in enumerate(vals):
                if not np.isfinite(y):ax.text(x[j]+.1,0,"N/A",rotation=90,ha="center",va="bottom",fontsize=7)
    ax.set(xticks=x,xticklabels=labels,ylabel="73-day energy + wear cost (kEUR)")
    ax.legend(frameon=False,ncol=4,fontsize=7,loc="upper center",bbox_to_anchor=(.5,1.15));ax.grid(axis="y",alpha=.15);save(fig,"exp06_controller_cost_comparison")
    fig,axs=plt.subplots(2,2,figsize=(7.09,4.6),sharex=True,layout="constrained")
    for case,ax in zip(cases,axs.flat):
        g=tr[(tr.case==case)&(tr.grid_limit_kw==600)]
        for seed,h in g.groupby("seed"):
            ax.plot(h.episode,-h.training_reward/1000,label=str(seed),lw=.9)
        ax.set(title=case.replace("_llm"," LLM ")+"%",ylabel="Negative training reward (kEUR)")
        ax.grid(alpha=.15)
    for ax in axs[-1]:ax.set_xlabel("Training episode")
    axs[0,0].legend(title="Seed",frameon=False,fontsize=7,ncol=3)
    save(fig,"exp06_learning_curves")
    v=summary[summary.grid_limit_kw==350].set_index("case").loc[cases]
    fig,ax=plt.subplots(figsize=(7.09,2.9),layout="constrained")
    for i,(col,label,color) in enumerate([("rule_unserved_mwh","Price rule","#D55E00"),("mpc_unserved_mwh","MPC","#0072B2"),("unserved_mwh","Q-learning","#CC79A7")]):
        ax.bar(x+(i-1)*.25,v[col],.25,label=label,color=color)
    ax.set(xticks=x,xticklabels=labels,ylabel="Unserved test demand (MWh)")
    ax.legend(frameon=False,ncol=3,fontsize=8);ax.grid(axis="y",alpha=.15);save(fig,"exp06_grid_reliability")
    g=full[(full.case=="B200_llm75")&(full.grid_limit_kw==350)&full.selected_by_validation].iloc[:192];t=np.arange(len(g))*DT
    fig,axs=plt.subplots(3,1,figsize=(7.09,5.3),sharex=True,layout="constrained")
    axs[0].step(t,g.price_eur_mwh,where="post",color=".25");axs[0].set(ylabel="Price (EUR/MWh)")
    axs[1].step(t,g.charge_kw-g.discharge_kw,where="post",label="Executed",color="#CC79A7")
    axs[1].step(t,g.action_request_kw,where="post",label="Requested",color=".45",alpha=.7,lw=.8)
    axs[1].set(ylabel="Battery AC power (kW)");axs[1].legend(frameon=False,ncol=2)
    axs[2].plot(np.arange(len(g)+1)*DT,np.r_[g.soc_start_kwh.iloc[0],g.soc_end_kwh],color="#0072B2");axs[2].set(ylabel="Stored energy (kWh)",xlabel="Elapsed test time (h)")
    for ax in axs:ax.grid(alpha=.15)
    save(fig,"exp06_rl_dispatch")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
