import numpy as np
import pandas as pd
from scripts.exp11c import workload,SEEDS,PROFILES,series

def library():
    return pd.DataFrame([dict(hardware=h,task=t,replay_energy_kwh=v) for h in ("H100","B200") for t in ("LLM","Diffusion") for v in (.25,.5,.75)])
def test_repeatability_and_seed_diversity():
    ix=pd.date_range("2026-07-20",periods=192,freq="15min",tz="UTC")
    a,*_=workload(ix,library(),"H100",.25,SEEDS[0],PROFILES[0])
    b,*_=workload(ix,library(),"H100",.25,SEEDS[0],PROFILES[0])
    c,*_=workload(ix,library(),"H100",.25,SEEDS[1],PROFILES[0])
    assert np.array_equal(a,b) and not np.array_equal(a,c)
    assert np.array_equal(a[::4],a[1::4])
def test_staggered_idle_and_bounds():
    ix=pd.date_range("2026-07-20",periods=192,freq="15min",tz="UTC")
    a,active,idle=workload(ix,library(),"B200",.75,SEEDS[0],PROFILES[1])
    assert idle>0 and active.min()==32 and active.max()==64
    assert np.any((active>32)&(active<64)) and (a>0).all()
    assert not np.array_equal(a[::4],a[1::4])
def test_thermal_history():
    ix=pd.date_range("2026-07-20",periods=192,freq="15min",tz="UTC")
    a=np.full(192,200.);z=series(ix,a,np.ones(192),np.full(192,24.),np.full(192,4.),np.zeros(192))
    assert np.allclose(z["room"],24.) and np.allclose(z["facility"],260.)
