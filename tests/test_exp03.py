import numpy as np
import pandas as pd
from experiments.exp03 import dispatch_step,pv_profile

CFG={"battery_kwh":1000.,"battery_kw":250.,"min_soc":.1,"max_soc":.9,"eta_charge":.95,"eta_discharge":.95,"grid_import_kw":600.,"grid_export_kw":0.}

def test_charge_and_loss():
    s,c,d,i,e,u,n,b,l=dispatch_step(100,500,100,CFG)
    assert c==250 and d==i==e==n==0 and u==150
    assert np.isclose(s,159.375) and np.isclose(l,3.125)
    assert abs(b)<1e-9

def test_discharge_and_loss():
    s,c,d,i,e,u,n,b,l=dispatch_step(400,0,500,CFG)
    assert d==250 and i==150 and c==e==u==n==0
    assert np.isclose(s,500-62.5/.95)
    assert np.isclose(l,62.5*(1/.95-1)) and abs(b)<1e-9

def test_empty_battery_grid_limit():
    s,c,d,i,e,u,n,b,l=dispatch_step(500,0,100,dict(CFG,grid_import_kw=350))
    assert s==100 and i==350 and n==150 and d==0 and abs(b)<1e-9

def test_full_battery_export_and_curtailment():
    s,c,d,i,e,u,n,b,l=dispatch_step(100,500,900,dict(CFG,grid_export_kw=100))
    assert s==900 and c==0 and e==100 and u==300 and abs(b)<1e-9

def test_terminal_charge_disabled():
    s,c,d,i,e,u,n,b,l=dispatch_step(100,500,100,CFG,False)
    assert s==100 and c==0 and u==400

def test_pv_bounds():
    ix=pd.date_range("2026-01-01",periods=35040,freq="15min",tz="UTC")
    pv=pv_profile(ix,500)
    assert pv.min()==0 and 0<pv.max()<=500
    assert np.array_equal(pv_profile(ix,0),np.zeros(len(ix)))
