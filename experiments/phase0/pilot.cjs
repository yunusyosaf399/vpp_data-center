"use strict";
function runPilot() {
  // Synthetic, deterministic development fixture; not field measurements.
  const dt=.25, eta=.95, q=25, rated=750, ramp=300, days=3, T=days*96;
  const scenarios=["reference","high_load","equal_energy_event_burst"];
  const rows=[];
  function profile(scenario) {
    return Array.from({length:T},(_,t)=>{
      const d=Math.floor(t/96), h=(t%96)*dt;
      let it=388+75*Math.sin(2*Math.PI*(h-8)/24)+35*Math.sin(2*Math.PI*h/6)+25*d;
      if(scenario==="high_load") it*=1.35;
      // For each day, 16 quarters gain 120 kW, 32 quarters lose 60 kW.
      if(scenario==="equal_energy_event_burst") it+=(h>=16&&h<20?120:h>=8&&h<16?-60:0);
      const pv=500*Math.max(0,Math.sin(Math.PI*(h-6)/12));
      const load=1.30*it, dr=h>=16&&h<20&&d>0;
      const price=h>=16&&h<21?.20:h>=10&&h<15?.055:.10;
      return {it,pv,net:load-pv,dr,cap:dr?150:550,price};
    });
  }
  function experiment(data,capacity) {
    const lo=Math.round(.30*capacity/q), hi=Math.round(.90*capacity/q), start=Math.round(.55*capacity/q);
    const steps=Array.from({length:15},(_,i)=>i-7);
    const p=steps.map(a=>a<0?-a*q*eta/dt:-a*q/(eta*dt)); // positive AC discharge
    const m=steps.length, n=(hi-lo+1)*m, zero=7;
    const ix=(e,k)=>(e-lo)*m+k;
    const tol=1e-7;
    const next=Array.from({length:n},(_,i)=>{
      const e=lo+Math.floor(i/m), prev=i%m;
      return steps.flatMap((a,k)=>{
        const en=e+a;
        return en>=lo&&en<=hi&&Math.abs(p[k])<=rated+tol&&Math.abs(p[k]-p[prev])<=ramp+tol
          ?[{k,j:ix(en,k)}]:[];
      });
    });
    const choice=new Int8Array(T*n).fill(-1);
    const viable=Array.from({length:T+1},()=>new Uint8Array(n));
    const last=ix(start,zero);
    viable[T][last]=1;
    let v=new Float64Array(n).fill(Infinity), c=new Float64Array(n).fill(Infinity);
    v[last]=c[last]=0;
    function stage(r,k) {
      const g=r.net-p[k], cost=dt*(r.price*Math.max(g,0)-.5*r.price*Math.max(-g,0)+.02*Math.abs(p[k]));
      return {short:dt*Math.max(0,g-r.cap),cost};
    }
    for(let t=T-1;t>=0;t--) {
      const nv=new Float64Array(n).fill(Infinity), nc=new Float64Array(n).fill(Infinity);
      const st=steps.map((_,k)=>stage(data[t],k));
      for(let i=0;i<n;i++) for(const {k,j} of next[i]) {
        if(!viable[t+1][j]) continue;
        viable[t][i]=1;
        const a=st[k].short+v[j], b=st[k].cost+c[j];
        if(a<nv[i]-tol||(Math.abs(a-nv[i])<=tol&&b<nc[i]-tol)){
          nv[i]=a;nc[i]=b;choice[t*n+i]=k;
        }
      }
      v=nv;c=nc;
    }
    function evaluate(method) {
      let i=last, prevP=0, end=start*q, minE=end, maxE=end, maxRamp=0;
      let cost=0,drShort=0,contractShort=0,allShort=0,drCount=0,good=0,through=0,peak=-Infinity;
      for(let t=0;t<T;t++){
        const r=data[t], e=lo+Math.floor(i/m);
        let k=zero;
        if(method==="oracle") k=choice[t*n+i];
        if(method==="causal_rule"){
          // Uses current measurements and terminal reachability (time/physics only).
          const desired=r.net>r.cap?r.net-r.cap:r.dr?0:r.price<.07?-400:r.price>.15&&e>start?300:0;
          let best=Infinity, dist=Infinity;
          for(const a of next[i]){
            if(!viable[t+1][a.j]) continue;
            const short=stage(r,a.k).short, delta=Math.abs(p[a.k]-desired);
            if(short<best-tol||(Math.abs(short-best)<=tol&&delta<dist-tol)){
              k=a.k;best=short;dist=delta;
            }
          }
        }
        const target=next[i].find(a=>a.k===k);
        if(!target||!viable[t+1][target.j]) throw Error("invalid action");
        i=target.j;
        end=(lo+Math.floor(i/m))*q;
        const g=r.net-p[k], short=dt*Math.max(0,g-r.cap);
        allShort+=short; cost+=stage(r,k).cost; through+=dt*Math.abs(p[k]);peak=Math.max(peak,g);
        if(r.dr){drCount++;drShort+=short;if(g<=r.cap+1e-6)good++;}
        else contractShort+=short;
        minE=Math.min(minE,end);maxE=Math.max(maxE,end);maxRamp=Math.max(maxRamp,Math.abs(p[k]-prevP));prevP=p[k];
      }
      if(i!==last||minE<lo*q-tol||maxE>hi*q+tol||maxRamp>ramp+tol)throw Error("constraint violation");
      if(method==="oracle"&&Math.abs(allShort-v[last])>1e-5)throw Error("DP replay mismatch");
      const round=x=>Math.round(x*10000)/10000;
      return {method,service_shortfall_kWh:round(allShort),DR_shortfall_kWh:round(drShort),non_DR_contract_shortfall_kWh:round(contractShort),
        DR_compliance_pct:round(100*good/drCount),DR_intervals:drCount,cost_including_throughput_EUR:round(cost),peak_import_kW:round(peak),
        throughput_kWh:round(through),initial_SOC:start*q/capacity,final_SOC:end/capacity,min_SOC:round(minE/capacity),max_SOC:round(maxE/capacity),max_ramp_kW:round(maxRamp)};
    }
    const res=["no_battery","causal_rule","oracle"].map(evaluate);
    if(res[2].service_shortfall_kWh>Math.min(res[0].service_shortfall_kWh,res[1].service_shortfall_kWh)+1e-4)throw Error("oracle not optimal");
    return res;
  }
  for(const scenario of scenarios) {
    const data=profile(scenario), energy=data.reduce((s,r)=>s+r.it*dt,0);
    if(scenario==="equal_energy_event_burst"&&Math.abs(energy-profile("reference").reduce((s,r)=>s+r.it*dt,0))>1e-6)throw Error("workload energy not preserved");
    for(const capacity of [2000,4000]) for(const result of experiment(data,capacity))
      rows.push({scenario,capacity_kWh:capacity,IT_energy_kWh:Math.round(energy*100)/100,...result});
  }
  return {status:"synthetic_development_pilot_not_publication_evidence",days,dt,eta,q,rated,ramp,rows,
    checks:["same start/end SOC and zero final battery power","SOC, power and ramp feasibility","equal energy burst","oracle objective replay and dominance on service shortfall"], 
    objective:"lexicographic minimum sum of DR and non-DR contract exceedance energy, then tariff cost plus throughput charge; oracle has perfect foresight and 25 kWh internal-energy lattice"};
}
if(require.main===module) console.log(JSON.stringify(runPilot(),null,2));
module.exports=runPilot;
