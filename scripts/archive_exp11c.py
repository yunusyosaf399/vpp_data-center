import os,sys,json,hashlib
from pathlib import Path
from PIL import Image
p=Path(sys.argv[1]);s=json.loads((p/"summary.json").read_text());assert s["scenarios"]==288 and len(s["pairs"])==288 and len(s["workloads"])==24
assert len(list(p.glob("ts_*.csv.gz")))==48
files=[]
for f in sorted(p.iterdir()):
    if not f.is_file():continue
    assert f.stat().st_size<95_000_000
    r={"path":f.name,"bytes":f.stat().st_size,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()}
    if f.suffix in (".png",".tiff"):
        with Image.open(f) as im:
            dpi=[float(x) for x in im.info["dpi"]];assert min(dpi)>=(599 if f.suffix==".png" else 999)
            r.update(dpi=dpi,pixels=list(im.size))
    files.append(r)
for stem in ("exp11c_robust_tradeoff","exp11c_feasibility"):
    assert all((p/(stem+"."+ext)).is_file() for ext in ("pdf","png","tiff"))
(p/"manifest.json").write_text(json.dumps({"source_commit":os.environ["GITHUB_SHA"],"workflow_run_id":os.environ["GITHUB_RUN_ID"],"run_attempt":os.environ["GITHUB_RUN_ATTEMPT"],"frozen_archive_commit":s["frozen_archive_commit"],"frozen_run":s["frozen_run"],"files":files},indent=2))
