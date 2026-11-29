import numpy as np
from experiments.exp01 import metrics, gpu_power_columns

def test_constant_power():
    t=np.arange(101)*.1
    m=metrics(t,np.full(101,1000.),.1)
    assert np.isclose(m["mean_kw"],1)
    assert np.isclose(m["gpu_energy_kwh"],10/3600)
    assert m["excluded_intervals"]==0

def test_gap_not_integrated():
    m=metrics([0,.1,10,10.1],[1000]*4,.1)
    assert np.isclose(m["covered_s"],.2)
    assert m["excluded_intervals"]==1

def test_power_selection():
    cols=[f"GPU {i} Power (W)" for i in range(8)]
    assert gpu_power_columns(cols+["GPU 0 Power Limit (W)"],"H100")==cols
    assert gpu_power_columns(cols[:-1],"B200")==[]
    assert gpu_power_columns(["GPU Power [W]","GPU Power Limit [W]"],"RTX3060")==["GPU Power [W]"]
