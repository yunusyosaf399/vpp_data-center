"""Validate new revision artifacts; do not overwrite the original evidence freeze."""
import hashlib,json,os,sys
from pathlib import Path
from PIL import Image
p=Path(sys.argv[1]); report=json.loads((p/"summary.json").read_text()); gate=json.loads((p/"acceptance.json").read_text())
assert len(report["causal_audit"])==48 and len(report["results"])==16
files=[]
for f in sorted(p.iterdir()):
    if not f.is_file():continue
    assert f.stat().st_size<95_000_000
    r={"path":f.name,"bytes":f.stat().st_size,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()}
    if f.suffix in (".png",".tiff"):
        with Image.open(f) as im:
            dpi=[float(x) for x in im.info["dpi"]]
            assert min(dpi)>= (599 if f.suffix==".png" else 999)
            r.update(dpi=dpi,pixels=list(im.size))
    files.append(r)
for stem in ("exp11a_corrected_benchmark","exp11a_independent_audit"):
    assert all((p/(stem+"."+ext)).is_file() for ext in ("pdf","png","tiff"))
assert len(list(p.glob("oracle_*.csv.gz")))==gate["audited_incumbents"]
(p/"manifest.json").write_text(json.dumps({"source_commit":os.environ["GITHUB_SHA"],"workflow_run_id":os.environ["GITHUB_RUN_ID"],"run_attempt":os.environ["GITHUB_RUN_ATTEMPT"],"frozen_archive_commit":report["frozen_archive_commit"],"frozen_run":report["frozen_run"],"acceptance":gate,"files":files},indent=2))
