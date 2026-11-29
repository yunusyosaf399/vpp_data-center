"""EXP02c: exploratory lumped-room thermal model and constrained cooling."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
OUT=ROOT/"results"/"exp02c"
DT=.25

def thermal_step(t, ambient, it, c, ua, cap, target, dt=DT):
    """Constant inputs per step, exact first-order RC solution; kW, kWh/K, hours."""
    if c<=0 or ua<=0 or cap<0 or dt<=0 or it<0:
        raise ValueError("Invalid thermal input")
    a=np.exp(-ua*dt/c)
    g=-np.expm1(-ua*dt/c)
    # Calculate cooling needed to reach target at end of interval.
    free_end=a*t+g*(ambient+it/ua)
    requested=max(0.,ua*(free_end-target)/g)
    q=min(requested,cap)
    equilibrium=ambient+(it-q)/ua
    end=a*t+g*equilibrium
    avg=equilibrium+(t-equilibrium)*g*c/(ua*dt)
    envelope=ua*(ambient-avg)
    residual=c*(end-t)-(it+envelope-q)*dt
    return end,q,requested,envelope,residual

def synthetic_ambient(index, offset):
    local=index.tz_convert("Europe/Berlin")
    day=local.dayofyear.to_numpy()
    hour=local.hour.to_numpy()+local.minute.to_numpy()/60
    return 12+10*np.cos(2*np.pi*(day-200)/365.25)+4*np.cos(2*np.pi*(hour-15)/24)+offset

def simulate(d, index, cfg):
    ambient=synthetic_ambient(index,cfg["ambient_offset_c"])
    it=d.it_kw_assumed.to_numpy(float)
    if not np.isfinite(it).all() or (it<0).any():
        raise ValueError("Invalid IT power")
    # Illustrative COP, not fitted to equipment measurements.
    cop=np.clip(3.5-.06*(ambient-20),2.,6.)
    temp=np.empty(len(it)+1);temp[0]=24.
    q=np.empty(len(it));req=q.copy();env=q.copy();err=q.copy()
    for i in range(len(it)):
        temp[i+1],q[i],req[i],env[i],err[i]=thermal_step(temp[i],ambient[i],it[i],cfg["c_kwh_k"],cfg["ua_kw_k"],cfg["cap_kw_th"],24.)
    cooling=q/cop
    aux=.05*it
    facility=it+cooling+aux
    price=d.price_eur_mwh.to_numpy(float)
    cost=facility*DT*price/1000
    if np.max(np.abs(err))>1e-8:raise AssertionError("Thermal energy closure failed")
    if (q<0).any() or (q>cfg["cap_kw_th"]+1e-8).any():raise AssertionError("Cooling capacity bound failed")
    if not np.isfinite(facility).all():raise ValueError("Nonfinite facility power")
    frame=pd.DataFrame({"utc_start":index,"case":d.case.iloc[0],"thermal_scenario":cfg["name"],"ambient_synthetic_c":ambient,"room_start_c":temp[:-1],"room_end_c":temp[1:],"it_kw_assumed":it,"cooling_kw_th":q,"cooling_requested_kw_th":req,"envelope_heat_kw":env,"cop_assumed":cop,"cooling_electric_kw":cooling,"external_aux_kw_assumed":aux,"facility_kw_modeled":facility,"price_eur_mwh":price,"energy_only_cost_eur":cost,"thermal_residual_kwh":err})
    # Count intervals that exceed temperature threshold at either endpoint;
    # not exact hours above threshold. Solution monotonic within each interval.
    exceed=np.maximum(temp[:-1],temp[1:])>27+1e-8
    summ={"case":d.case.iloc[0],"thermal_scenario":cfg["name"],"annual_it_mwh":float(it.sum()*DT/1000),"annual_cooling_mwh":float(cooling.sum()*DT/1000),"annual_facility_mwh":float(facility.sum()*DT/1000),"annual_energy_only_cost_eur":float(cost.sum()),"annual_effective_pue":float(facility.sum()/it.sum()),"max_room_c":float(temp.max()),"intervals_touching_above_27c":int(exceed.sum()),"cooling_saturation_intervals":int((req>cfg["cap_kw_th"]+1e-8).sum()),"max_balance_residual_kwh":float(np.abs(err).max()),"peak_facility_kw":float(facility.max())}
    return frame,summ

def save(fig,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results"/"exp02b"/"scenario_timeseries.csv")
    configs=[{"name":"reference","ambient_offset_c":0.,"c_kwh_k":40.,"ua_kw_k":2.,"cap_kw_th":600.},{"name":"warm","ambient_offset_c":5.,"c_kwh_k":40.,"ua_kw_k":2.,"cap_kw_th":600.},{"name":"limited_cooling","ambient_offset_c":0.,"c_kwh_k":40.,"ua_kw_k":2.,"cap_kw_th":300.}]
    frames=[];s=[]
    for case,d in data.groupby("case"):
        d=d.reset_index(drop=True)
        index=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
        if len(index)!=35040 or not (np.diff(index.asi8)==900*10**9).all():raise ValueError("Invalid time grid")
        for cfg in configs:
            f,r=simulate(d,index,cfg);frames.append(f);s.append(r)
    full=pd.concat(frames,ignore_index=True);summary=pd.DataFrame(s)
    full.to_csv(OUT/"thermal_timeseries.csv.gz",index=False,compression="gzip")
    summary.to_csv(OUT/"thermal_summary.csv",index=False)
    report={"configurations":configs,"temperature_target_c":24,"exploratory_threshold_c":27,"results":s,"limitations":["Synthetic ambient profile and uncalibrated RC, COP, capacity and auxiliary parameters.","All IT power modeled as heat in one well-mixed thermal zone. No rack hotspots, humidity, coolant loops, measured weather or facility validation.","Perfect within-step load knowledge used by reference temperature tracking; not a deployable forecast controller.","Fixed PUE is replaced, not added to cooling. External auxiliary power assumed 5% of IT, outside thermal zone.","Intervals touching threshold exceedance are not exact duration above threshold.","Energy-only cost, no tariff, local renewables, battery or workload optimization."]}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2),flush=True)
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    colors=["#0072B2","#D55E00","#009E73"]
    fig,axs=plt.subplots(1,2,figsize=(7.09,3.2),layout="constrained")
    ref=summary[summary.thermal_scenario=="reference"]
    labels=[x.replace("_llm","\nLLM ")+"%" for x in ref.case]
    x=np.arange(len(ref))
    axs[0].bar(x,ref.annual_it_mwh,label="IT",color=colors[0])
    axs[0].bar(x,ref.annual_cooling_mwh,bottom=ref.annual_it_mwh,label="Cooling",color=colors[1])
    axs[0].bar(x,ref.annual_facility_mwh-ref.annual_it_mwh-ref.annual_cooling_mwh,bottom=ref.annual_it_mwh+ref.annual_cooling_mwh,label="External auxiliary",color="0.65")
    axs[0].set(xticks=x,xticklabels=labels,ylabel="Annual modeled energy (MWh)",title="(a) Reference energy")
    axs[0].legend(frameon=False,fontsize=7)
    for i,cfg in enumerate(configs):
        v=summary[summary.thermal_scenario==cfg["name"]].set_index("case").loc[ref.case]
        axs[1].plot(x,v.max_room_c,marker=["o","s","^"][i],color=colors[i],label=cfg["name"].replace("_"," "))
    axs[1].axhline(27,color="0.4",ls="--",lw=.8,label="Scenario threshold")
    axs[1].set(xticks=x,xticklabels=labels,ylabel="Maximum modeled room temperature (°C)",title="(b) Capacity sensitivity")
    axs[1].legend(frameon=False,fontsize=7)
    for ax in axs:ax.grid(axis="y",alpha=.15)
    save(fig,"exp02c_energy_and_temperature")
    sub=full[full.case=="B200_llm75"]
    limited=sub[sub.thermal_scenario=="limited_cooling"].reset_index(drop=True)
    hottest=int(limited.room_end_c.idxmax())
    begin=max(0,min(hottest-48,len(limited)-192))
    window=slice(begin,begin+192)
    t=np.arange(192)*DT
    fig,axs=plt.subplots(2,1,figsize=(7.09,4.4),sharex=True,layout="constrained")
    for i,cfg in enumerate(configs):
        g=sub[sub.thermal_scenario==cfg["name"]].reset_index(drop=True).iloc[window]
        axs[0].plot(t,g.room_end_c,label=cfg["name"].replace("_"," "),color=colors[i],lw=1)
        axs[1].step(t,g.cooling_electric_kw,where="post",color=colors[i],lw=.9)
    axs[0].axhline(27,ls="--",color=".4",lw=.8,label="Scenario threshold")
    axs[0].set(ylabel="Room temperature (°C)",title="(a) Simulated thermal response")
    axs[0].legend(frameon=False,ncol=2,fontsize=8,loc="upper left")
    axs[1].set(ylabel="Cooling electrical power (kW)",xlabel="Elapsed time (h)",title="(b) Cooling electricity")
    for a in axs:a.grid(alpha=.15)
    save(fig,"exp02c_capacity_stress_window")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
