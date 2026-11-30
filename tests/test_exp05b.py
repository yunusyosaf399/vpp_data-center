import numpy as np
from experiments.exp04 import CFG
from experiments.exp05 import solve_dispatch
from experiments.exp05b import forecast,project

def test_forecasts_no_future_leakage():
    a=np.arange(1000,dtype=float);b=a*2
    x,y=forecast(a,b,700,96)
    a[701:]=1e9;b[701:]=1e9
    p,q=forecast(a,b,700,96)
    assert np.array_equal(x,p) and np.array_equal(y,q)
    assert x[0]==700 and y[0]==1400

def test_projection_grid_headroom():
    z=project(550,0,100,CFG,250,0)
    assert z[1]==50 and z[3]==600 and abs(z[6])<1e-9

def test_projection_service_priority():
    z=project(500,0,500,dict(CFG,grid_import_kw=350),250,0)
    assert z[1]==0 and z[2]==150 and z[3]==350 and z[5]==0

def test_projection_no_discharge_into_pv():
    z=project(100,300,500,CFG,0,250)
    assert z[2]==0 and z[4]==200

def test_solver_general_boundary():
    s,f=solve_dispatch([200,200],[0,0],[100,200],CFG,terminal_intervals=0,initial_soc=200,target_soc=100,time_limit=10)
    assert s["incumbent_available"] and np.isclose(f.soc_start_kwh.iloc[0],200) and np.isclose(f.soc_end_kwh.iloc[-1],100)
