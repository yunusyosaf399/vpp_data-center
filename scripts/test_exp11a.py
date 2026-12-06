import numpy as np
from experiments.exp04 import CFG,DT
from scripts.exp11a import solve,required,thermostat_proof,audit

def fixture(n=4):
    it=np.full(n,100.);cap=np.full(n,150.);amb=np.full(n,24.);cop=np.full(n,4.)
    return it,cap,amb,cop

def test_negative_price_no_import_curtailment():
    it,cap,amb,cop=fixture()
    # fixed workload exact thermostat => 130 kW facility, 200 kW PV.
    s,f=solve(it,cap,np.full(4,200.),np.full(4,-100.),amb,cop,24.,CFG,0.,1,True,"matched",terminal_intervals=4,time_limit=10.)
    assert s["valid_incumbent"] and np.allclose(f.grid_import_kw,0) and np.allclose(f.curtailment_kw,70)
    assert s["audit"]["import_curtailment_intervals"]==0

def test_discharge_cannot_dump_into_pv_surplus():
    it,cap,amb,cop=fixture()
    s,f=solve(it,cap,[0,250,0,0],[-200,500,50,100],amb,cop,24.,CFG,0.,1,True,"matched",terminal_intervals=1,time_limit=10.)
    assert s["valid_incumbent"] and abs(f.discharge_kw.iloc[1])<1e-6
    assert s["audit"]["terminal_discharge_error_kw"]<1e-5

def test_greedy_terminal_minimum():
    it,cap,amb,cop=fixture(6)
    s,f=solve(it,cap,np.zeros(6),[-200,-200,100,100,100,100],amb,cop,24.,CFG,0.,1,True,"matched",terminal_intervals=4,time_limit=10.)
    assert s["valid_incumbent"] and f.charge_kw.iloc[:2].sum()>0
    assert np.allclose(f.charge_kw.iloc[-4:],0)
    assert s["audit"]["terminal_discharge_error_kw"]<1e-5

def test_deadline_and_thermostat_certificate():
    assert np.allclose(required(np.array([1.,2.,3.,4.]),2),[0,0,1,10])
    it,cap,amb,cop=fixture()
    assert thermostat_proof(it,cap,amb,24.,.3)["certified"]
    assert not thermostat_proof(it,cap,amb,25.,.3)["certified"]
    s,f=solve(it,cap,np.zeros(4),[200,0,100,200],amb,cop,24.,CFG,.3,1,True,"matched",terminal_intervals=1,time_limit=10.)
    assert s["valid_incumbent"] and s["audit"]["max_overdue_kwh"]<1e-5 and abs(f.backlog_kwh.iloc[-1])<1e-5

def test_lp_lower_bound():
    it,cap,amb,cop=fixture()
    args=(it,cap,np.array([0,200,0,0]),np.array([-100,-100,200,300]),amb,cop,24.,CFG,.3,1)
    lp,_=solve(*args,False,"matched",terminal_intervals=1,time_limit=10.)
    mi,f=solve(*args,True,"matched",terminal_intervals=1,time_limit=10.)
    assert lp["status"]==0 and mi["valid_incumbent"] and lp["objective_eur"]<=mi["objective_eur"]+1e-6
