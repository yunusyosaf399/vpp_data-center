"""Independent continuous-action LP check of the synthetic phase-0 fixture.
The first stage relaxes charge/discharge exclusivity. If stage two has no
simultaneous charge/discharge, its feasible solution attains the LP bound.
Not empirical or publication evidence.
"""
import json
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

DT, ETA, T = .25, .95, 288

def solve(scenario, capacity):
    t = np.arange(T); h = t % 96 * DT; day = t // 96
    it = 388 + 75*np.sin(2*np.pi*(h-8)/24) + 35*np.sin(2*np.pi*h/6) + 25*day
    if scenario == 'high_load': it *= 1.35
    if scenario == 'equal_energy_event_burst': it += np.where((h>=16)&(h<20),120,np.where((h>=8)&(h<16),-60,0))
    net = 1.30*it - 500*np.maximum(0,np.sin(np.pi*(h-6)/12))
    dr = (h>=16)&(h<20)&(day>0); cap = np.where(dr,150,550)
    price = np.where((h>=16)&(h<21),.20,np.where((h>=10)&(h<15),.055,.10))
    # block layout: charge, discharge, post-step energy, import, export, slack
    C,D,E,I,X,S = (np.arange(T)+k*T for k in range(6)); n=6*T
    eq = lil_matrix((2*T+2,n)); rhs = np.zeros(2*T+2)
    ub = lil_matrix((3*T+1,n)); lim = np.zeros(3*T+1)
    for j in range(T):
        eq[j,E[j]]=1; eq[j,C[j]]=-ETA*DT; eq[j,D[j]]=DT/ETA
        if j: eq[j,E[j-1]]=-1
        else: rhs[j]=.55*capacity
        eq[T+j,I[j]]=1; eq[T+j,X[j]]=-1; eq[T+j,C[j]]=-1; eq[T+j,D[j]]=1; rhs[T+j]=net[j]
        ub[j,I[j]]=1; ub[j,X[j]]=-1; ub[j,S[j]]=-1; lim[j]=cap[j]
        for sign,k in [(1,T+j),(-1,2*T+j)]:
            ub[k,D[j]]=sign; ub[k,C[j]]=-sign
            if j: ub[k,D[j-1]]=-sign; ub[k,C[j-1]]=sign
            lim[k]=300
    eq[-2,E[-1]]=1; rhs[-2]=.55*capacity
    eq[-1,D[-1]]=1; eq[-1,C[-1]]=-1
    primary=np.zeros(n); primary[S]=DT
    secondary=np.zeros(n); secondary[I]=DT*price; secondary[X]=-DT*.5*price; secondary[C]=secondary[D]=DT*.02
    bounds=[(0,750)]*(2*T)+[(.30*capacity,.90*capacity)]*T+[(0,None)]*(3*T)
    args=dict(A_eq=eq.tocsr(),b_eq=rhs,bounds=bounds,method='highs')
    a=linprog(primary,A_ub=ub[:-1].tocsr(),b_ub=lim[:-1],**args)
    if not a.success: raise RuntimeError(a.message)
    ub[-1,:]=primary; lim[-1]=a.fun+1e-6
    b=linprog(secondary,A_ub=ub.tocsr(),b_ub=lim,**args)
    if not b.success: raise RuntimeError(b.message)
    z=b.x; p=z[D]-z[C]; g=net-p; short=np.maximum(g-cap,0)*DT
    overlap=int(np.count_nonzero(np.minimum(z[C],z[D])>1e-6))
    assert abs(z[E[-1]]-.55*capacity)<1e-6 and abs(p[-1])<1e-6
    assert np.max(np.abs(np.diff(np.r_[0,p])))<=300+1e-6
    assert abs(short.sum()-a.fun)<1e-4
    return dict(scenario=scenario,capacity_kWh=capacity,LP_lower_bound_kWh=float(a.fun),service_shortfall_kWh=float(short.sum()),DR_shortfall_kWh=float(short[dr].sum()),non_DR_contract_shortfall_kWh=float(short[~dr].sum()),DR_compliance_pct=float(100*np.mean(g[dr]<=cap[dr]+1e-6)),cost_including_throughput_EUR=float(b.fun),simultaneous_charge_discharge_intervals=overlap,continuous_optimum_certified=(overlap==0),final_SOC=float(z[E[-1]]/capacity))

if __name__=='__main__':
    rows=[solve(s,c) for s in ['reference','high_load','equal_energy_event_burst'] for c in [2000,4000]]
    print(json.dumps(rows,indent=2))
