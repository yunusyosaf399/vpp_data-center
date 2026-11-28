"""Phase 2 synthetic fixture: deadline-aware preemptible workload scheduling.
Computing work is represented by IT-energy equivalents, not measured jobs.
"""
import json, time
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, vstack
from battery import profile as original, forecast, plan as battery_plan
DT=.25; T=288; CAP=4000.; TARGET=.55*CAP; ETA=.95; FLEX=.2; WINDOW=16; H=48; IT_CAP=850.; FLEX_CAP=220.

def profile(s):
    net,lim,price,dr=original(s); h=np.arange(T)%96*DT
    pv=500*np.maximum(0,np.sin(np.pi*(h-6)/12)); it=(net+pv)/1.3
    return it,pv,lim,price,dr

def deadline(r): return min(T,r+WINDOW)

def plan(t,fixed,pv,limit,price,jobs,battery,e,p,peak,weight):
    n=len(fixed); C,D,E,I,X,S=(np.arange(n)+k*n for k in range(6)); P=6*n
    edges=[(r,j) for r in jobs for j in range(max(t,r)-t,min(t+n,deadline(r))-t)]
    m=P+1+len(edges); by_t=[[] for _ in range(n)]; by_job={r:[] for r in jobs}
    for k,(r,j) in enumerate(edges,P+1): by_t[j].append(k);by_job[r].append(k)
    eq=[];rhs=[];ub=[];lim=[]
    def a(terms,v):eq.append(terms);rhs.append(v)
    def b(terms,v):ub.append(terms);lim.append(v)
    for j in range(n):
        a([(E[j],1),(C[j],-ETA*DT),(D[j],DT/ETA)]+([(E[j-1],-1)] if j else []),0 if j else e)
        a([(I[j],1),(X[j],-1),(C[j],-1),(D[j],1)]+[(k,-1.3/DT) for k in by_t[j]],1.3*fixed[j]-pv[j])
        b([(I[j],1),(X[j],-1),(S[j],-1)],limit[j]);b([(I[j],1),(P,-1)],0)
        for sign in (1,-1):b([(D[j],sign),(C[j],-sign)]+([(D[j-1],-sign),(C[j-1],sign)] if j else []),300+(sign*p if j==0 else 0))
        if by_t[j]:b([(k,1) for k in by_t[j]],DT*min(FLEX_CAP,IT_CAP-fixed[j]))
    for r,ks in by_job.items():
        if deadline(r)>t+n or not ks:raise ValueError('deadline outside horizon')
        a([(k,1) for k in ks],jobs[r])
    a([(E[-1],1)],TARGET);a([(D[-1],1),(C[-1],-1)],0)
    def mat(rows):
        rr=[];cc=[];vv=[]
        for i,row in enumerate(rows):
            for k,v in row:rr.append(i);cc.append(k);vv.append(v)
        return coo_matrix((vv,(rr,cc)),shape=(len(rows),m)).tocsr()
    bounds=[(0,750 if battery else 0)]*(2*n)+[(.30*CAP,.90*CAP)]*n+[(0,None)]*(3*n)+[(max(0,peak),None)]+[(0,None)]*len(edges)
    obj=np.zeros(m);obj[S]=DT;cost=np.zeros(m);cost[I]=DT*price;cost[X]=-DT*.5*price;cost[C]=cost[D]=DT*.02;cost[P]=weight
    for k,(r,j) in enumerate(edges,P+1):cost[k]=1e-6*(t+j-r)
    A=mat(ub);opts=dict(A_eq=mat(eq),b_eq=rhs,bounds=bounds,method='highs')
    first=linprog(obj,A_ub=A,b_ub=lim,**opts)
    if not first.success:raise RuntimeError(f'primary t={t}: {first.message}')
    second=linprog(cost,A_ub=vstack([A,coo_matrix(obj.reshape(1,-1))]).tocsr(),b_ub=np.r_[lim,first.fun+1e-6],**opts)
    if not second.success:raise RuntimeError(f'secondary t={t}: {second.message}')
    z=second.x
    if np.max(np.minimum(z[C],z[D]))>1e-6 or np.max(np.minimum(z[I],z[X]))>1e-6:raise RuntimeError('nonexact LP relaxation')
    return z[D]-z[C],{(r,t+j):float(z[k]) for k,(r,j) in enumerate(edges,P+1)},first.fun

def run(s,mode,method,weight=0.):
    it,pv,lim,price,dr=profile(s);battery=mode in 'BD';flex=mode in 'CD'
    arrivals=FLEX*it*DT if flex else np.zeros(T)
    # No new flexible admissions if the full deadline window extends past the study.
    arrivals[T-WINDOW+1:]=0.;fixed=it-arrivals/DT
    pending={};finished=np.zeros(T);action=[];energies=[TARGET];actual_it=[];grid=[];peak=0.;p=0.;e=TARGET;delays=0.;max_delay=0;backlog=[];trace=[];bound=None;start=time.perf_counter()
    if method=='oracle':u,work,bound=plan(0,fixed,pv,lim,price,{r:v for r,v in enumerate(arrivals) if v>0},battery,e,p,0,weight)
    for t in range(T):
        if arrivals[t]>0:pending[t]=float(arrivals[t])
        if mode=='A':v=0.;execs={}
        elif method=='oracle':v=u[t];execs={r:work.get((r,t),0.) for r in pending}
        elif method=='mpc':
            n=min(H,T-t);f=forecast(it,t,n,'seasonal');predpv=forecast(pv,t,n,'seasonal');f[0]=fixed[t]
            # Unreleased jobs are forecast as immediate exogenous load, never scheduled in advance.
            z,w,_=plan(t,f,predpv,lim[t:t+n],price[t:t+n],pending,battery,e,p,peak,weight);v=z[0];execs={r:w.get((r,t),0.) for r in pending}
        else:raise ValueError(method)
        done=0.
        for r,x in execs.items():
            assert r<=t<deadline(r) and -1e-6<=x<=pending[r]+1e-5
            x=max(0.,min(x,pending[r]));pending[r]-=x;finished[r]+=x;done+=x;delays+=x*(t-r)*DT
            if x>1e-7:max_delay=max(max_delay,t-r)
        for r in list(pending):
            if deadline(r)==t+1:assert pending[r]<1e-5,(s,mode,method,t,r,pending[r])
            if pending[r]<1e-8:del pending[r]
        load=fixed[t]+done/DT;g=1.3*load-pv[t]-v;e+=DT*(max(-v,0)*ETA-max(v,0)/ETA)
        assert load<=IT_CAP+1e-5 and done/DT<=FLEX_CAP+1e-5
        assert .30*CAP-1e-5<=e<=.90*CAP+1e-5 and abs(v)<=750+1e-5 and abs(v-p)<=300+1e-5
        if not battery:assert abs(v)<1e-6
        action.append(v);energies.append(e);actual_it.append(load);grid.append(g);p=v;peak=max(peak,g);backlog.append(sum(pending.values()));trace.append([t,load,v,e/CAP,g,lim[t],backlog[-1]])
    assert np.max(np.abs(finished-arrivals))<1e-5 and abs(sum(actual_it)*DT-sum(it)*DT)<1e-5 and abs(e-TARGET)<1e-5 and abs(p)<1e-5
    g=np.array(grid);u=np.array(action);short=np.maximum(g-lim,0)*DT
    if bound is not None:assert abs(short.sum()-bound)<1e-4
    cost=DT*np.sum(price*np.maximum(g,0)-.5*price*np.maximum(-g,0)+.02*np.abs(u))
    out=dict(scenario=s,mode=mode,method=method,peak_weight_EUR_kW=weight,shortfall_kWh=float(short.sum()),DR_shortfall_kWh=float(short[dr].sum()),non_DR_shortfall_kWh=float(short[~dr].sum()),DR_compliance_pct=float(100*np.mean(g[dr]<=lim[dr]+1e-6)),peak_import_kW=float(g.max()),non_DR_peak_kW=float(g[~dr].max()),cost_EUR=float(cost),throughput_kWh=float(DT*np.abs(u).sum()),IT_energy_kWh=float(sum(actual_it)*DT),flex_energy_kWh=float(arrivals.sum()),mean_delay_h=float(delays/max(arrivals.sum(),1e-12)),max_delay_h=max_delay*DT,max_backlog_kWh=float(max(backlog)),deadline_miss_kWh=float(np.maximum(arrivals-finished,0).sum()),min_SOC=float(min(energies)/CAP),max_SOC=float(max(energies)/CAP),final_SOC=float(e/CAP),runtime_s=time.perf_counter()-start)
    return out,trace

def main():
    root=Path(__file__).parent;rows=[];traces={}
    for s in ('reference','high_load','burst'):
        for mode,method,w in [('A','mpc',0),*[(m,k,0) for m in 'BCD' for k in ('oracle','mpc')],('D','mpc',1.)]:
            r,tr=run(s,mode,method,w);rows.append(r);traces[f'{s}_{mode}_{method}_{w}']=tr;print(json.dumps(r),flush=True)
            (root/'results.json').write_text(json.dumps(rows,indent=2)+'\n');(root/'traces.json').write_text(json.dumps({'columns':['interval','IT_kW','battery_kW','SOC','grid_kW','limit_kW','backlog_kWh'],'traces':traces},separators=(',',':'))+'\n')
    for s in ('reference','high_load','burst'):
        by={(r['mode'],r['method']):r for r in rows if r['scenario']==s and r['peak_weight_EUR_kW']==0}
        assert by['D','oracle']['shortfall_kWh']<=min(by['B','oracle']['shortfall_kWh'],by['C','oracle']['shortfall_kWh'])+1e-4
        for m in 'BCD':assert by[m,'oracle']['shortfall_kWh']<=by[m,'mpc']['shortfall_kWh']+1e-4
    print('PASS: 24 runs, job conservation/deadlines, IT capacity, SOC/power/ramp, terminal settlement, LP checks, oracle dominance')
if __name__=='__main__':main()
