import numpy as np
from scripts.exp11b import known_prices,plan,select_policy,POLICIES
from experiments.exp04 import CFG,DT

def test_price_vintage_and_no_future_leak():
    p=np.arange(300,dtype=float);days=np.repeat(["a","b","c","d"],[96,96,96,12])
    i=180;h=32
    a=known_prices(p,days,i,h,"delivery_day")
    assert np.array_equal(a[:12],p[i:192])
    assert np.array_equal(a[12:],p[96:116])
    q=p.copy();q[192:]=1e9
    assert np.array_equal(a,known_prices(q,days,i,h,"delivery_day"))
    b=known_prices(p,days,i,h,"persistence")
    q=p.copy();q[i+1:]=1e9
    assert np.array_equal(b,known_prices(q,days,i,h,"persistence"))

def test_planner_ramp_penalty():
    n=8;it=np.full(n,200.);pv=np.zeros(n);amb=np.full(n,24.);cop=np.full(n,4.)
    price=np.array([-100,200,-100,200,-100,200,-100,200],float)
    z,*_=plan(it,pv,price,amb,cop,300.,100.,260.,CFG,[],0.,4,POLICIES["day_cost"],200)
    p=dict(POLICIES["day_cost"],ramp=100.)
    w,*_=plan(it,pv,price,amb,cop,300.,100.,260.,CFG,[],0.,4,p,200)
    assert z is not None and w is not None
    assert np.abs(np.diff(np.r_[260,w[:,3]])).sum()<=np.abs(np.diff(np.r_[260,z[:,3]])).sum()+1e-6

def test_final_inventory_and_charge():
    n=8;it=np.full(n,200.)
    z,*_=plan(it,np.zeros(n),np.full(n,100.),np.full(n,24.),np.full(n,4.),300.,100.,260.,CFG,[],0.,4,POLICIES["day_grid_reserve"],8)
    assert z is not None and np.allclose(z[:,1:3],0)

def test_global_selection_feasibility_first():
    rows=[]
    for p in ("day_cost","day_ramp_low","day_ramp_high","day_grid_reserve"):
        for case in ("a","b"):
            feasible=p!="day_ramp_low" or case=="a"
            rows.append(dict(case=case,grid_limit_kw=350.,flex_fraction=.1,deadline_hours=2,policy=p,feasible=feasible,unserved_mwh=0 if feasible else .1,objective_eur=100 if feasible else None,p95_abs_ramp_kw_h=50 if p=="day_grid_reserve" else 100))
    name,records=select_policy(rows);assert name=="day_grid_reserve"
