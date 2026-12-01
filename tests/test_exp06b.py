import numpy as np
import pandas as pd
from gymnasium.utils.env_checker import check_env
from experiments.exp04 import CFG,TRAIN
from experiments.exp06b import lag_features,observation,action_step,VPPEnv,N_OBS,LOOKBACK

def test_causal_features():
    n=1000;ix=pd.date_range("2026-01-01",periods=n,freq="15min",tz="UTC")
    l=np.arange(n,dtype=float);p=l.copy();v=np.zeros(n)
    a=lag_features(ix,l,v,p,600)
    l[801:]=1e6;p[801:]=1e6
    b=lag_features(ix,l,v,p,600)
    assert np.array_equal(a[:801],b[:801]) and a.shape==(n,N_OBS-2)

def test_continuous_action_and_constraint():
    nxt,r,_=action_step(550,0,100,100,CFG,.5,False)
    assert r["charge_kw"]==50 and r["grid_import_kw"]==600 and r["discharge_kw"]==0
    assert np.isclose(nxt,111.875) and abs(r["bus_residual_kw"])<1e-8

def test_reward_and_terminal():
    nxt,r,reward=action_step(200,0,100,500,CFG,1.,True)
    assert r["charge_kw"]==0 and r["discharge_kw"]==200
    assert np.isclose(reward,-(r["import_cost_eur"]+r["wear_cost_eur"]+r["penalty_eur"])/10)

def test_service_priority():
    _,r,_=action_step(500,0,0,500,dict(CFG,grid_import_kw=350),1.,False)
    assert r["unserved_kw"]==0 and r["discharge_kw"]==150 and r["charge_kw"]==0

def test_training_environment():
    d={"case":"toy","cfg":CFG,"load":np.full(TRAIN,200.),"pv":np.zeros(TRAIN),"price":np.full(TRAIN,100.),"features":np.zeros((TRAIN,N_OBS-2),np.float32)}
    e=VPPEnv([d],window=192)
    check_env(e,skip_render_check=True)
    obs,_=e.reset(seed=17)
    assert obs.shape==(N_OBS,) and LOOKBACK<=e.start<=TRAIN-192
    for _ in range(192):obs,reward,done,truncated,info=e.step(np.array([.5],np.float32))
    assert done and not truncated and "metrics" in info
    assert np.isclose(info["metrics"]["terminal_soc_kwh"],100)
