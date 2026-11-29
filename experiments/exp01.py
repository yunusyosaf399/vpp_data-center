"""EXP01: measured workload characterization; no facility-power inference."""
from pathlib import Path
import csv, hashlib, json, re, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare"
OUT = ROOT / "results" / "exp01"

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024*1024), b""):
            h.update(b)
    return h.hexdigest()

def read_csv(path):
    with path.open("rb") as f:
        if f.read(128).startswith(b"version https://git-lfs.github.com/spec/v1"):
            raise ValueError("Unhydrated Git LFS pointer")
    for encoding in ("utf-8-sig", "cp1252", "utf-16"):
        try:
            with path.open(encoding=encoding) as f:
                sample = f.read(16384)
            sep = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
            return pd.read_csv(path, encoding=encoding, sep=sep, low_memory=False)
        except (UnicodeError, csv.Error, pd.errors.ParserError):
            continue
    raise ValueError("Could not parse CSV")

def num(s):
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce")
    return pd.to_numeric(s.astype(str).str.strip().str.replace(",", ".", regex=False), errors="coerce")

def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

def gpu_power_columns(columns, hardware):
    """Conservative: absolute watts, not limits, rails, percentages or totals plus per-GPU."""
    candidates = []
    for col in columns:
        n = norm(col)
        if not ("gpu" in n and "power" in n):
            continue
        if re.search(r"limit|percent|percentage|voltage|rail|pcie|connector|memory|core power|maximum|minimum|target|tdp|cap|average", n) or "%" in col:
            continue
        if not re.search(r"\b(w|watt|watts)\b", n):
            continue
        candidates.append(col)
    if hardware == "RTX3060":
        exact = [c for c in candidates if norm(c) in ("gpu power w", "gpu board power w", "gpu total power w", "gpu power draw w")]
        return exact if len(exact)==1 else []
    indexed = {}
    for c in candidates:
        n = norm(c)
        m = re.search(r"\bgpu\s*(\d+)\b", n) or re.search(r"\bgpu\s+(?:power(?:\s+draw|\s+usage)?\s+)(\d+)\b", n)
        if m:
            indexed.setdefault(int(m.group(1)), []).append(c)
    if len(indexed)==8 and all(len(v)==1 for v in indexed.values()):
        return [indexed[k][0] for k in sorted(indexed)]
    return []

def time_axis(df, nominal):
    cols = {norm(c):c for c in df.columns}
    for key in ("timestamp", "datetime", "date time", "time stamp", "time"):
        if key not in cols:
            continue
        s = df[cols[key]]
        if key=="time" and "date" in cols:
            s = df[cols["date"]].astype(str)+" "+s.astype(str)
        if pd.api.types.is_numeric_dtype(s):
            a=num(s).to_numpy(float)
            d=np.diff(a)
            pos=d[np.isfinite(d)&(d>0)]
            if len(pos):
                for scale in (1, .001, .000001, .000000001):
                    if .2*nominal <= np.median(pos)*scale <= 5*nominal:
                        return (a-a[0])*scale, "numeric_timestamp_inferred_scale"
        else:
            try:
                t=pd.to_datetime(s, errors="coerce", format="mixed", utc=True)
                a=(t-t.iloc[0]).dt.total_seconds().to_numpy(float)
                d=np.diff(a); pos=d[np.isfinite(d)&(d>0)]
                if len(pos) and .2*nominal <= np.median(pos) <= 5*nominal:
                    return a, "parsed_timestamp"
            except (TypeError, ValueError):
                pass
    return np.arange(len(df))*nominal, "nominal_interval_estimate"

def metrics(t, p, nominal):
    t=np.asarray(t,float); p=np.asarray(p,float)
    good=np.isfinite(p)&(p>=0)
    d=np.diff(t)
    valid=good[:-1]&good[1:]&np.isfinite(d)&(d>0)&(d<=5*nominal)
    dt=d[valid]
    e=np.sum((p[:-1][valid]+p[1:][valid])*.5*dt)
    v=p[good]
    if not len(v) or not len(dt):
        raise ValueError("No valid power samples or intervals")
    ramp=np.abs(np.diff(p)[valid]/dt)
    return dict(samples=int(len(p)),valid_samples=int(len(v)),covered_s=float(dt.sum()),
                excluded_intervals=int(len(d)-len(dt)),mean_kw=float(e/dt.sum()/1000),
                peak_kw=float(v.max()/1000),p95_kw=float(np.percentile(v,95)/1000),
                std_kw=float(v.std()/1000),gpu_energy_kwh=float(e/3600000),
                ramp_p95_kw_s=float(np.percentile(ramp,95)/1000))

def hardware_for(path):
    return "H100" if "H100" in path.parts else "B200" if "B200" in path.parts else "RTX3060"

def save(fig, stem):
    for ext,dpi in (("pdf",None),("png",600),("tiff",1000)):
        kwargs={"dpi":dpi} if dpi else {}
        if ext=="tiff":
            kwargs["pil_kwargs"]={"compression":"tiff_lzw"}
        fig.savefig(OUT / f"{stem}.{ext}", bbox_inches="tight", **kwargs)
    plt.close(fig)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    files=sorted(p for p in ROOT.rglob("*") if p.is_file() and p.suffix.lower()==".csv" and not any(x in p.relative_to(ROOT).parts for x in (".git",".venv","results")))
    inventory=[]; results=[]; examples={}; seen={}
    for p in files:
        rel=p.relative_to(ROOT).as_posix()
        row={"path":rel,"bytes":p.stat().st_size}
        try:
            digest=sha256(p); row["sha256"]=digest
            with p.open("rb") as f:
                if f.read(128).startswith(b"version https://git-lfs.github.com/spec/v1"):
                    raise ValueError("Unhydrated Git LFS pointer")
            if digest in seen:
                row.update(status="duplicate",duplicate_of=seen[digest]); inventory.append(row); continue
            seen[digest]=rel
            df=read_csv(p)
            row.update(status="read",rows=len(df),columns=len(df.columns),
                       missing_cells=int(df.isna().sum().sum()),headers=list(df.columns))
            if RAW in p.parents:
                hardware=hardware_for(p); nominal=.1 if hardware=="RTX3060" else .02
                row["hardware"]=hardware
                cols=gpu_power_columns(df.columns,hardware)
                row["selected_gpu_power_columns"]=cols
                if not cols:
                    row["status"]="unresolved_power_schema"
                else:
                    a=pd.concat([num(df[c]) for c in cols],axis=1)
                    a=a.where(a>=0)
                    power=a.sum(axis=1,min_count=len(cols)).to_numpy(float)
                    t,source=time_axis(df,nominal)
                    m=metrics(t,power,nominal)
                    task=p.relative_to(RAW).parts[1]
                    results.append(dict(path=rel,sha256=digest,hardware=hardware,task=task,time_source=source,**m))
                    if hardware not in examples:
                        examples[hardware]=(t,power)
            else:
                row["sample_values"]=[str(v)[:100] for v in df.iloc[0].tolist()] if len(df) else []
        except Exception as exc:
            row.update(status="error",error=str(exc))
        inventory.append(row)
    (OUT/"inventory.json").write_text(json.dumps(inventory,indent=2,ensure_ascii=False),encoding="utf-8")
    table=pd.DataFrame(results)
    table.to_csv(OUT/"workload_metrics.csv",index=False)
    counts=pd.Series([r["status"] for r in inventory]).value_counts().to_dict()
    summary={"csv_paths":len(files),"unique_hashes":len(seen),"status_counts":counts,"characterized_workloads":len(results)}
    plt.rcParams.update({"font.size":9,"axes.labelsize":9,"axes.spines.top":False,"axes.spines.right":False,"pdf.fonttype":42,"savefig.facecolor":"white"})
    if len(table):
        groups=table.groupby("hardware")
        agg=groups.agg(sessions=("mean_kw","size"),median_mean_kw=("mean_kw","median"),median_peak_kw=("peak_kw","median"),median_gpu_energy_kwh=("gpu_energy_kwh","median"))
        summary["hardware_summary"]=json.loads(agg.to_json(orient="index"))
        agg.to_csv(OUT/"hardware_summary.csv")
        fig,ax=plt.subplots(figsize=(3.54,2.8),layout="constrained")
        labels=sorted(examples)
        ax.boxplot([table.loc[table.hardware==h,"mean_kw"] for h in labels],tick_labels=labels,showmeans=True)
        ax.set(ylabel="Mean measured GPU power (kW)",xlabel="Hardware")
        ax.grid(axis="y",alpha=.25)
        save(fig,"exp01_gpu_power_distribution")
        fig,ax=plt.subplots(figsize=(7.09,3.0),layout="constrained")
        for h,(t,p) in examples.items():
            stride=max(1,len(t)//5000)
            ax.plot(t[::stride]/60,p[::stride]/1000,label=h,lw=.8)
        ax.set(xlabel="Elapsed time (min)",ylabel="Measured GPU power (kW)")
        ax.legend(frameon=False); ax.grid(alpha=.2)
        save(fig,"exp01_example_gpu_power_traces")
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2),flush=True)
    for r in inventory:
        if r["status"] in ("error","unresolved_power_schema"):
            print("UNRESOLVED",r["path"],r.get("error",r.get("headers",[])),flush=True)
    if counts.get("error",0) or not results:
        return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
