import numpy as np
from experiments.exp04 import CFG, step, threshold_candidates

def test_low_price_charge_grid():
    z=step(200,0,0,100,CFG,"price_rule",20,100)
    assert z[1]==250 and z[3]==450 and z[2]==0
    assert np.isclose(z[0],159.375) and abs(z[6])<1e-9

def test_high_price_discharge():
    z=step(200,0,200,500,CFG,"price_rule",20,100)
    assert z[2]==200 and z[3]==0 and z[1]==0
    assert abs(z[6])<1e-9

def test_grid_headroom():
    z=step(550,0,0,100,CFG,"price_rule",20,100)
    assert z[1]==50 and z[3]==600 and z[5]==0

def test_grid_limit_priority():
    z=step(500,0,0,500,dict(CFG,grid_import_kw=350),"price_rule",20,100)
    assert z[2]==250 and z[1]==0 and z[5]==0

def test_pv_surplus_charge():
    z=step(100,300,50,100,CFG,"price_rule",20,100)
    assert z[1]==200 and z[3]==0 and abs(z[6])<1e-9

def test_terminal():
    z=step(100,0,-100,500,CFG,"price_rule",20,100,True)
    assert z[2]==100 and z[1]==0
    z=step(100,300,-100,500,CFG,"price_rule",20,100,True)
    assert z[1]==0 and z[4]==200

def test_quantile_pairs():
    a=list(threshold_candidates(np.arange(100)))
    assert len(a)==9 and all(lo<hi for _,_,lo,hi in a)
