"""EXP03: explicit AC-bus VPP physics and feasibility scenarios (not optimized dispatch)."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT
OUT=ROOT/"results"/"exp03"
DT=.25

def pv_profile(index, rated_kw):
    """Illustrative clear-sky-like profile, not measured site irradiance or yield."""
    # Use fixed CET (UTC+1) solar-clock proxy, not daylight-saving civil time.
    clock=index+pd.Timedelta(hours=1)
    day=clock.dayofyear.to_numpy()
    hour=clock.hour.to_numpy()+clock.minute.to_numpy()/60+DT/2
    season=np.cos(2*np.pi*(day-172)/365.25)
    daylight=12+4*season
    phase=(hour-12+daylight/2)/daylight
    shape=np.where((phase>0)&(phase<1),np.sin(np.pi*phase),0.)
    return rated_kw*(.65+.15*season)*np.maximum(shape,0.)

def dispatch_step(load, pv, soc, cfg, allow_charge=True):
    """Single interval AC-bus balance. Battery state is DC stored energy in kWh."""
    cap=cfg["battery_kwh"]; lo=cfg["min_soc"]*cap; hi=cfg["max_soc"]*cap
    eta_c=cfg["eta_charge"]; eta_d=cfg["eta_discharge"]; p=cfg["battery_kw"]
    if not (0<eta_c<=1 and 0<eta_d<=1 and 0<=lo<=hi<=cap and lo-1e-8<=soc<=hi+1e-8 and min(load,pv,p,cap,cfg["grid_import_kw"],cfg["grid_export_kw"])>=0):
        raise ValueError("Invalid physical input")
    surplus=max(pv-load,0.)
    deficit=max(load-pv,0.)
    charge=min(surplus,p,max(0.,hi-soc)/(eta_c*DT)) if allow_charge else 0.
    discharge=min(deficit,p,max(0.,soc-lo)*eta_d/DT)
    new_soc=soc+DT*(eta_c*charge-discharge/eta_d)
    grid_import=min(cfg["grid_import_kw"],max(0.,deficit-discharge))
    unmet=max(0.,deficit-discharge-grid_import)
    grid_export=min(cfg["grid_export_kw"],max(0.,surplus-charge))
    curtail=max(0.,surplus-charge-grid_export)
    served=load-unmet
    balance=pv+grid_import+discharge-served-charge-grid_export-curtail
    loss=DT*((1-eta_c)*charge+(1/eta_d-1)*discharge)
    return new_soc,charge,discharge,grid_import,grid_export,curtail,unmet,balance,loss

def simulate(d,cfg):
    ix=pd.DatetimeIndex(pd.to_datetime(d.utc_start,utc=True))
    if len(ix)!=35040 or not (np.diff(ix.asi8)==900*10**9).all():
        raise ValueError("Invalid time grid")
    load=d.facility_kw_modeled.to_numpy(float)
    price=d.price_eur_mwh.to_numpy(float)
    temperature=np.maximum(d.room_start_c,d.room_end_c).to_numpy(float)
    if not np.isfinite(np.column_stack([load,price,temperature])).all() or (load<0).any():
        raise ValueError("Invalid scenario")
    # Thermal inputs come from feasible reference EXP02c, not constrained cooling.
    if (temperature>27+1e-8).any():raise ValueError("Thermally infeasible reference input")
    pv=pv_profile(ix,cfg["pv_kwp"])
    soc=np.empty(len(ix)+1)
    soc[0]=cfg["min_soc"]*cfg["battery_kwh"]
    rows=np.empty((len(ix),8))
    # No charging in final 24 h; verify terminal inventory equals starting energy.
    # This avoids counting leftover battery energy as free annual savings.
    for i in range(len(ix)):
        step=dispatch_step(load[i],pv[i],soc[i],cfg,i<len(ix)-96)
        soc[i+1]=step[0]; rows[i]=step[1:]
    charge,discharge,imp,exp,curtail,unmet,balance,loss=rows.T
    eps=1e-7
    if np.max(np.abs(balance))>eps:raise AssertionError("AC bus balance")
    if np.max(np.abs(np.diff(soc)-DT*(cfg["eta_charge"]*charge-discharge/cfg["eta_discharge"])))>eps:raise AssertionError("SOC balance")
    if (soc<cfg["min_soc"]*cfg["battery_kwh"]-eps).any() or (soc>cfg["max_soc"]*cfg["battery_kwh"]+eps).any():raise AssertionError("SOC bounds")
    if (charge>cfg["battery_kw"]+eps).any() or (discharge>cfg["battery_kw"]+eps).any() or (imp>cfg["grid_import_kw"]+eps).any() or (exp>cfg["grid_export_kw"]+eps).any():raise AssertionError("Power bounds")
    if ((charge>eps)&(discharge>eps)).any() or ((imp>eps)&(exp>eps)).any():raise AssertionError("Simultaneous opposing flows")
    if abs(soc[-1]-soc[0])>eps:raise AssertionError("Noncyclic annual inventory")
    # No export remuneration, demand charges, taxes or operating costs in EXP03.
    import_cost=imp*DT*price/1000
    feasible=bool(unmet.max()<=eps)
    mwh=lambda x:float(np.sum(x)*DT/1000)
    frame=pd.DataFrame({"utc_start":ix,"case":d.case.iloc[0],"vpp_scenario":cfg["name"],"facility_demand_kw":load,"pv_available_kw":pv,"battery_charge_kw":charge,"battery_discharge_kw":discharge,"soc_start_kwh":soc[:-1],"soc_end_kwh":soc[1:],"grid_import_kw":imp,"grid_export_kw":exp,"pv_curtailment_kw":curtail,"unserved_facility_kw":unmet,"bus_residual_kw":balance,"battery_loss_kwh":loss,"max_room_c":temperature,"price_eur_mwh":price,"import_energy_cost_eur":import_cost})
    # Annual whole-system energy closure includes battery losses and inventory.
    residual=(pv.sum()+imp.sum()-exp.sum()-curtail.sum()-(load-unmet).sum())*DT-loss.sum()-(soc[-1]-soc[0])
    if abs(residual)>1e-6:raise AssertionError("Annual energy balance")
    summary={"case":d.case.iloc[0],"vpp_scenario":cfg["name"],"electrically_feasible":feasible,"facility_demand_mwh":mwh(load),"pv_available_mwh":mwh(pv),"pv_curtailed_mwh":mwh(curtail),"grid_import_mwh":mwh(imp),"grid_export_mwh":mwh(exp),"battery_charge_mwh":mwh(charge),"battery_discharge_mwh":mwh(discharge),"battery_loss_mwh":float(loss.sum()/1000),"equivalent_full_cycles_dc":float((discharge*DT/cfg["eta_discharge"]).sum()/cfg["battery_kwh"]) if cfg["battery_kwh"] else 0.,"unserved_mwh":mwh(unmet),"unserved_intervals":int((unmet>eps).sum()),"peak_grid_import_kw":float(imp.max()),"max_unserved_kw":float(unmet.max()),"terminal_soc_kwh":float(soc[-1]),"max_bus_residual_kw":float(np.abs(balance).max()),"annual_balance_residual_kwh":float(residual),"import_energy_cost_eur":float(import_cost.sum()) if feasible else None}
    return frame,summary

def save(fig,stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"{stem}.{ext}",bbox_inches="tight",**kw)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/"results"/"exp02c"/"thermal_timeseries.csv.gz")
    data=data[data.thermal_scenario=="reference"]
    base={"pv_kwp":0.,"battery_kwh":0.,"battery_kw":0.,"grid_import_kw":600.,"grid_export_kw":0.,"min_soc":.1,"max_soc":.9,"eta_charge":.95,"eta_discharge":.95}
    configs=[dict(base,name="grid_only"),dict(base,name="pv_only",pv_kwp=500.),dict(base,name="pv_battery",pv_kwp=500.,battery_kwh=1000.,battery_kw=250.),dict(base,name="restricted_grid",pv_kwp=500.,battery_kwh=1000.,battery_kw=250.,grid_import_kw=350.)]
    frames=[];summaries=[]
    for case,d in data.groupby("case"):
        d=d.reset_index(drop=True)
        for cfg in configs:
            f,s=simulate(d,cfg);frames.append(f);summaries.append(s)
    full=pd.concat(frames,ignore_index=True);summary=pd.DataFrame(summaries)
    if not summary[summary.vpp_scenario!="restricted_grid"].electrically_feasible.all():raise AssertionError("Reference grid capacity unexpectedly infeasible")
    # Compare only equal served demand and equal initial/final battery energy.
    baseline=summary[summary.vpp_scenario=="grid_only"].set_index("case")
    for s in summaries:
        s["energy_cost_change_vs_grid_only_pct"]=100*(s["import_energy_cost_eur"]/baseline.loc[s["case"],"import_energy_cost_eur"]-1) if s["electrically_feasible"] else None
    summary=pd.DataFrame(summaries)
    # Split compressed files by scenario to avoid GitHub per-file limits.
    for name,g in full.groupby("vpp_scenario"):
        g.to_csv(OUT/f"vpp_timeseries_{name}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    summary.to_csv(OUT/"vpp_summary.csv",index=False)
    report={"configurations":configs,"interval_hours":DT,"results":summaries,"limitations":["PV profile is synthetic and uncalibrated; no national SMARD PV series is treated as local generation.","Reference thermal demand is fixed and fully served only in feasible scenarios; no feedback from electrical shortage to IT or cooling model.","PV-surplus charging and deficit discharging are a physical demonstration, not price optimization. No grid charging or export in these scenarios.","Battery efficiency and ratings assumed; no ageing, inverter standby, reserve obligations, capex, network tariffs, demand charges or taxes.","Unserved demand indicates infeasibility, not accepted load shedding; no cost comparison for infeasible scenarios.","Annual battery state is cyclic; last 24 h charging disabled and terminal equality verified. All temperatures and facility loads are scenario estimates."]}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False),flush=True)
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    colors=["#555555","#0072B2","#009E73"]
    fig,axs=plt.subplots(1,2,figsize=(7.09,3.3),layout="constrained")
    cases=list(baseline.index);x=np.arange(len(cases));width=.25
    for i,name in enumerate(["grid_only","pv_only","pv_battery"]):
        v=summary[summary.vpp_scenario==name].set_index("case").loc[cases]
        axs[0].bar(x+(i-1)*width,v.grid_import_mwh,width,label=name.replace("_"," "),color=colors[i])
        axs[1].bar(x+(i-1)*width,v.import_energy_cost_eur/1000,width,color=colors[i])
    labels=[c.replace("_llm","\nLLM ")+"%" for c in cases]
    for ax in axs:ax.set_xticks(x,labels);ax.grid(axis="y",alpha=.15)
    axs[0].set(ylabel="Annual grid import (MWh)",title="(a) Energy")
    axs[1].set(ylabel="Annual import energy cost (kEUR)",title="(b) Cost")
    axs[0].legend(frameon=False,fontsize=7)
    save(fig,"exp03_annual_grid_energy_and_cost")
    g=full[(full.case=="B200_llm75")&(full.vpp_scenario=="pv_battery")].reset_index(drop=True)
    # Select a 48 h window containing the largest daily PV charging energy.
    day=g.battery_charge_kw.groupby(np.arange(len(g))//96).sum()
    start=min(int(day.idxmax())*96,len(g)-192);w=g.iloc[start:start+192]
    t=np.arange(len(w))*DT
    fig,axs=plt.subplots(3,1,figsize=(7.09,5.6),sharex=True,layout="constrained")
    for col,label,color in [("facility_demand_kw","Facility","#222222"),("pv_available_kw","PV available","#E69F00"),("grid_import_kw","Grid import","#0072B2")]:
        axs[0].step(t,w[col],where="post",label=label,color=color,lw=.9)
    axs[0].set(ylabel="Power (kW)",title="(a) Electrical balance")
    axs[0].legend(frameon=False,ncol=3,fontsize=8)
    axs[1].step(t,w.battery_charge_kw,where="post",label="Charge",color="#009E73")
    axs[1].step(t,-w.battery_discharge_kw,where="post",label="Discharge",color="#D55E00")
    axs[1].set(ylabel="Battery AC power (kW)",title="(b) Battery exchange")
    axs[1].legend(frameon=False,ncol=2,fontsize=8)
    axs[2].plot(np.arange(len(w)+1)*DT,np.r_[w.soc_start_kwh.iloc[0],w.soc_end_kwh],color="#0072B2")
    axs[2].axhline(100,ls="--",color=".5",lw=.8);axs[2].axhline(900,ls="--",color=".5",lw=.8)
    axs[2].set(ylabel="Stored energy (kWh)",xlabel="Elapsed time (h)",title="(c) State of charge")
    for ax in axs:ax.grid(alpha=.15)
    save(fig,"exp03_vpp_dispatch_and_soc")
    v=summary[summary.vpp_scenario=="restricted_grid"].set_index("case").loc[cases]
    fig,ax=plt.subplots(figsize=(7.09,2.8),layout="constrained")
    ax.bar(x,v.unserved_mwh,color="#D55E00");ax.set(xticks=x,xticklabels=labels,ylabel="Unserved modeled demand (MWh)",title="350 kW grid connection: feasibility stress test")
    ax.grid(axis="y",alpha=.15)
    save(fig,"exp03_grid_capacity_feasibility")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
