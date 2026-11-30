import numpy as np
from experiments.exp04 import CFG
from experiments.exp05 import solve_dispatch

def test_arbitrage_and_terminal():
    s,f=solve_dispatch([200,200],[0,0],[0,200],CFG,wear=0,terminal_intervals=0,time_limit=10)
    assert s["optimal_within_solver_tolerance"]
    assert f.charge_kw.iloc[0]>0 and f.discharge_kw.iloc[1]>0
    assert np.isclose(f.soc_end_kwh.iloc[-1],100)
    assert s["objective_eur"]<10

def test_negative_price_no_artificial_cycling():
    s,f=solve_dispatch([100],[0],[-100],CFG,terminal_intervals=0,time_limit=10)
    assert s["incumbent_available"]
    assert np.isclose(f.charge_kw.iloc[0],0) and np.isclose(f.discharge_kw.iloc[0],0)
    assert np.isclose(f.grid_import_kw.iloc[0],100)

def test_no_import_while_curtailing():
    s,f=solve_dispatch([100],[300],[-100],CFG,terminal_intervals=0,time_limit=10)
    assert s["incumbent_available"]
    assert np.isclose(f.grid_import_kw.iloc[0],0) and np.isclose(f.curtailment_kw.iloc[0],200)

def test_infeasible_service():
    s,f=solve_dispatch([500],[0],[100],dict(CFG,grid_import_kw=350),terminal_intervals=0,time_limit=10)
    assert s["solver_status"]==2 and f is None

def test_terminal_charge_prohibition():
    s,f=solve_dispatch([200,200],[0,0],[-100,200],CFG,terminal_intervals=2,time_limit=10)
    assert np.allclose(f.charge_kw,0) and np.allclose(f.discharge_kw,0)
