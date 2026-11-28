"""Independent replay of stored aggregate trajectories and causal forecast check."""
import json
from pathlib import Path
import numpy as np
from workload import profile, DT, CAP, TARGET, ETA, T, IT_CAP
from battery import forecast
root=Path(__file__).parent
rows=json.loads((root/'results.json').read_text()); stored=json.loads((root/'traces.json').read_text())['traces']
assert len(rows)==len(stored)==24
for r in rows:
    w=r['peak_weight_EUR_kW']; key=f"{r['scenario']}_{r['mode']}_{r['method']}_{w}"
    a=np.asarray(stored[key]); t,it,u,soc,g,lim,queue=a.T
    base,pv,cap,price,dr=profile(r['scenario'])
    assert np.array_equal(t,np.arange(T)) and np.allclose(lim,cap)
    assert np.max(np.abs(g-(1.3*it-pv-u)))<1e-6
    assert np.max(np.abs(soc*CAP-(TARGET+np.cumsum(DT*(np.maximum(-u,0)*ETA-np.maximum(u,0)/ETA)))))<1e-5
    assert abs(np.sum(it-base)*DT)<1e-5 and queue[-1]<1e-5 and np.min(queue)>=-1e-8
    assert np.max(it)<=IT_CAP+1e-5 and np.max(np.abs(u))<=750+1e-5 and np.max(np.abs(np.diff(np.r_[0,u])))<=300+1e-5
    assert abs(soc[-1]-.55)<1e-8 and abs(u[-1])<1e-6 and np.min(soc)>=.30-1e-8 and np.max(soc)<=.90+1e-8
    assert abs(np.maximum(g-lim,0).sum()*DT-r['shortfall_kWh'])<1e-6
    assert r['deadline_miss_kWh']<1e-5
    for x in (base,pv):
        for j in (0,47,95,96,120,240,287):
            changed=x.copy();changed[j+1:]+=9999;n=min(48,T-j)
            assert np.array_equal(forecast(x,j,n,'seasonal'),forecast(changed,j,n,'seasonal'))
print('PASS: independent aggregate replay of 24 traces; causal forecast future-mutation checks. Per-job deadlines checked inside simulator.')
