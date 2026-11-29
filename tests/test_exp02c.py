import numpy as np
from experiments.exp02c import thermal_step

def test_equilibrium():
    t,q,req,env,err=thermal_step(24,20,100,40,2,600,24)
    assert np.isclose(t,24)
    assert np.isclose(q,92)
    assert np.isclose(env,-8)
    assert abs(err)<1e-9

def test_capacity_and_balance():
    t,q,req,env,err=thermal_step(24,30,400,40,2,300,24)
    assert t>24 and q==300 and req>300
    assert abs(err)<1e-9

def test_no_heating():
    t,q,req,env,err=thermal_step(24,0,0,40,2,600,24)
    assert q==0 and t<24
    assert abs(err)<1e-9
