"""Synthetic development experiment; not empirical evidence."""
import json
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix
DT=.25; ETA=.95; T=288

def profile(s):
    t=np.arange(T); h=t%96*DT; d=t//96
    it=388+75*np.sin(2*np.pi*(h-8)/24)+35*np.sin(2*np.pi*h/6)+25*d
    if s=='high_load': it*=1.35
    if s=='burst': it+=np.where((h>=16)&(h<20),120,np.where((h>=8)&(h<16),-60,0))
    pv=500*np.maximum(0,np.sin(np.pi*(h-6)/12)); dr=(h>=16)&(h<20)&(d>0)
    return 1.3*it-pv,np.where(dr,150.,550.),np.where((h>=16)&(h<21),.20,np.where((h>=10)&(h<15),.055,.10)),dr

def plan(net,cap,price,e,p,capacity,target):
    n=len(net); C,D,E,I,X,S=(np.arange(n)+k*n for k in range(6)); m=6*n
    eq=lil_matrix((2*n+2,m)); b=np.zeros(2*n+2); ub=lil_matrix((3*n+1,m)); lim=np.zeros(3*n+1)
    for j in range(n):
        eq[j,E[j]]=1; eq[j,C[j]]=-ETA*DT; eq[j,D[j]]=DT/ETA
        if j: eq[j,E[j-1]]=-1
        else: b[j]=e
        eq[n+j,I[j]]=1; eq[n+j,X[j]]=-1; eq[n+j,C[j]]=-1; eq[n+j,D[j]]=1; b[n+j]=net[j]
        ub[j,I[j]]=1; ub[j,X[j]]=-1; ub[j,S[j]]=-1; lim[j]=cap[j]
        for sign,k in [(1,n+j),(-1,2*n+j)]:
            ub[k,D[j]]=sign; ub[k,C[j]]=-sign
            if j: ub[k,D[j-1]]=-sign; ub[k,C[j-1]]=sign
            lim[k]=300+(sign*p if j==0 else 0)
    eq[-2,E[-1]]=1; b[-2]=target; eq[-1,D[-1]]=1; eq[-1,C[-1]]=-1
    a=np.zeros(m); a[S]=DT; c=np.zeros(m); c[I]=DT*price; c[X]=-DT*.5*price; c[C]=c[D]=DT*.02
    args=dict(A_eq=eq.tocsr(),b_eq=b,bounds=[(0,750)]*(2*n)+[(.30*capacity,.90*capacity)]*n+[(0,None)]*(3*n),method='highs')
    r=linprog(a,A_ub=ub[:-1].tocsr(),b_ub=lim[:-1],**args)
    if not r.success: raise RuntimeError(r.message)
    ub[-1,:]=a; lim[-1]=r.fun+1e-6; r=linprog(c,A_ub=ub.tocsr(),b_ub=lim,**args)
    if not r.success: raise RuntimeError(r.message)
    if np.max(np.minimum(r.x[C],r.x[D]))>1e-6: raise RuntimeError('LP relaxation not exact')
    return r.x[D]-r.x[C]

def forecast(net,t,n,kind):
    ix=t+np.arange(n)
    if kind=='persistence': f=np.full(n,net[t])
    elif kind=='seasonal': f=net[np.where(ix>=96,ix-96,t).clip(0,t)].copy()
    else: raise ValueError(kind)
    f[0]=net[t]; return f

def run(s,capacity,kind,horizon):
    net,cap,price,dr=profile(s); e=target=.55*capacity; p=0.; actions=[]; energies=[e]
    for t in range(T):
        if kind=='none': u=0.
        elif kind=='oracle':
            if t==0: schedule=plan(net,cap,price,e,p,capacity,target)
            u=schedule[t]
        else:
            n=min(horizon,T-t); u=plan(forecast(net,t,n,kind),cap[t:t+n],price[t:t+n],e,p,capacity,target)[0]
        e+=DT*(-max(u,0)/ETA+max(-u,0)*ETA)
        assert .30*capacity-1e-5<=e<=.90*capacity+1e-5 and abs(u)<=750+1e-5 and abs(u-p)<=300+1e-5
        p=u; actions.append(u); energies.append(e)
    assert abs(e-target)<1e-5 and abs(p)<1e-5
    u=np.array(actions); g=net-u; short=np.maximum(g-cap,0)*DT
    return dict(scenario=s,capacity_kWh=capacity,method=kind,horizon_steps=horizon,shortfall_kWh=float(short.sum()),DR_shortfall_kWh=float(short[dr].sum()),non_DR_shortfall_kWh=float(short[~dr].sum()),DR_compliance_pct=float(100*np.mean(g[dr]<=cap[dr]+1e-6)),peak_kW=float(g.max()),cost_EUR=float(DT*np.sum(price*np.maximum(g,0)-.5*price*np.maximum(-g,0)+.02*np.abs(u))),throughput_kWh=float(DT*np.abs(u).sum()),min_SOC=float(min(energies)/capacity),max_SOC=float(max(energies)/capacity),final_SOC=float(e/capacity))

if __name__=='__main__':
    out=[]
    for s in ['reference','high_load','burst']:
        for k,h in [('none',0),('oracle',288),('persistence',16),('seasonal',16),('seasonal',48)]:
            row=run(s,4000,k,h); out.append(row); print(json.dumps(row),flush=True)
            with open('mpc_results.json','w') as f: json.dump(out,f,indent=2)
