"""EXP10f: descriptive seed statistics and reproducibility manifest."""
import hashlib,json,platform,subprocess,sys
import importlib.metadata as md
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from experiments.exp01 import ROOT,sha256
OUT=ROOT/"results/exp10f"
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[]
    for exp in ("exp06","exp06b"):
        s=json.loads((ROOT/"results"/exp/"summary.json").read_text())
        a=pd.DataFrame(s["all_seed_test_results"])
        for (case,lim),g in a.groupby(["case","grid_limit_kw"]):
            v=g.loc[g.feasible,"objective_eur"].dropna().to_numpy(float)
            rows.append(dict(experiment=exp,case=case,grid_limit_kw=float(lim),seeds=len(g),feasible_seeds=int(g.feasible.sum()),mean_cost_eur=float(v.mean()) if len(v) else None,sd_cost_eur=float(v.std(ddof=1)) if len(v)>1 else None,min_cost_eur=float(v.min()) if len(v) else None,max_cost_eur=float(v.max()) if len(v) else None,mean_unserved_mwh=float(g.unserved_mwh.mean())))
    pd.DataFrame(rows).to_csv(OUT/"seed_statistics.csv",index=False)
    pairs=[]
    for exp in ("exp10d","exp10e"):
        a=pd.read_csv(ROOT/"results"/exp/("paired_grid_metrics.csv" if exp=="exp10d" else "paired_compound.csv"))
        for lim,g in a.groupby("grid_limit_kw" if exp=="exp10d" else "reference_grid_kw"):
            pairs.append(dict(experiment=exp,grid_limit_kw=float(lim),pairs=len(g),both_feasible=int(g.both_feasible.sum())))
    pd.DataFrame(pairs).to_csv(OUT/"paired_coverage.csv",index=False)
    files=[]
    for folder in ("experiments","tests","smard","High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare","results"):
        for p in sorted((ROOT/folder).rglob("*")):
            if p.is_file() and (folder!="results" or p.name=="summary.json") and "__pycache__" not in p.parts and OUT not in p.parents:
                files.append(dict(path=p.relative_to(ROOT).as_posix(),sha256=sha256(p),bytes=p.stat().st_size))
    for name in ("requirements.txt",".github/workflows/exp01.yml","scripts/archive_results.py"):
        p=ROOT/name;files.append(dict(path=name,sha256=sha256(p),bytes=p.stat().st_size))
    pd.DataFrame(files).to_csv(OUT/"sha256_manifest.csv",index=False)
    env=dict(python=sys.version,platform=platform.platform(),commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),packages=sorted([f"{d.metadata['Name']}=={d.version}" for d in md.distributions()]))
    (OUT/"environment.json").write_text(json.dumps(env,indent=2))
    (OUT/"summary.json").write_text(json.dumps(dict(results=rows,paired_coverage=pairs,files_hashed=len(files),commit=env["commit"],limitations=["Seed variability is conditional on the same evaluation traces, not independent site samples.","No inferential confidence intervals or significance claims from small seed counts or dependent scenarios.","Paired coverage excludes infeasible costs; reliability failures retained.","Hashes identify inputs and code but do not establish licensing or independent validation."]),indent=2,allow_nan=False))
    a=pd.DataFrame(rows);fig,axs=plt.subplots(1,2,figsize=(7,4),layout="constrained")
    for ax,(exp,g) in zip(axs,a.groupby("experiment")):
        j=np.arange(len(g));ax.barh(j,g.feasible_seeds/g.seeds);ax.set(xlim=(0,1),yticks=j,yticklabels=[f"{c} / {l:g}" for c,l in zip(g.case,g.grid_limit_kw)],title=exp,xlabel="Feasible seed fraction")
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kw={"dpi":dpi} if dpi else {}
        if ext=="tiff":kw["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT/f"exp10f_seed_feasibility.{ext}",**kw)
    plt.close(fig)
if __name__=="__main__":main()
