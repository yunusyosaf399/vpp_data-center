import numpy as np
import pandas as pd
from experiments.exp06 import features,state,rollout,N_STATES,ACTIONS,rank
from experiments.exp04 import CFG

def test_features_causal():
    ix=pd.date_range("2026-01-01",periods=200,freq="15min",tz="UTC")
    l=np.full(200,200.);pv=np.zeros(200);p=np.arange(200,dtype=float);edges=[10,20,30,40,50]
    a=features(ix,l,pv,p,edges,600)
    p[151:]=1e9;l[151:]=1e9
    b=features(ix,l,pv,p,edges,600)
    assert np.array_equal(a[:151],b[:151])

def test_state_bounds():
    assert state(0,100,False,100,900)==0
    assert state(4*6*7*3-1,900,True,100,900)==N_STATES-1

def test_evaluation_frozen_and_terminal():
    q=np.zeros((N_STATES,len(ACTIONS)));q[:,3]=1.
    copy=q.copy();n=192
    s,f=rollout(np.full(n,200.),np.zeros(n),np.full(n,50.),np.zeros(n,int),CFG,q,keep=True)
    assert np.array_equal(q,copy) and s["feasible"] and s["terminal_soc_equal"]
    assert np.allclose(f[-96:,2],0) and np.isclose(f[-1,1],100)

def test_training_updates():
    q=np.zeros((N_STATES,len(ACTIONS)))
    n=192
    rollout(np.full(n,200.),np.zeros(n),np.full(n,50.),np.zeros(n,int),CFG,q,training=True,rng=np.random.default_rng(17),epsilon=1.)
    assert np.any(q!=0)

def test_selection_prioritizes_feasibility():
    a={"feasible":True,"unserved_mwh":0.,"terminal_soc_kwh":100.,"raw_import_plus_wear_eur":1000.}
    b=dict(a,feasible=False,unserved_mwh=.001,raw_import_plus_wear_eur=0.)
    assert rank(a,83)<rank(b,17)
