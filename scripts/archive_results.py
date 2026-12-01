"""Build versioned manuscript archive from successful Actions artifacts."""
from pathlib import Path
import hashlib, json, os, shutil, sys
from PIL import Image
from archive_utils import normalized_dpi

root=Path(sys.argv[1]); dest=Path(sys.argv[2]); source=Path(sys.argv[3])
dest.mkdir(parents=True,exist_ok=False)
manifest=[]
for folder in sorted(root.glob("exp*-results")):
    exp=folder.name.removesuffix("-results")
    target=dest/exp; target.mkdir()
    for f in sorted(folder.rglob("*")):
        if not f.is_file(): continue
        rel=f.relative_to(folder)
        out=target/rel; out.parent.mkdir(parents=True,exist_ok=True)
        if f.name=="inventory.json":
            rows=json.loads(f.read_text(encoding="utf-8"))
            for r in rows:r.pop("sample_values",None)
            out.write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding="utf-8")
        else:shutil.copy2(f,out)
        rec={"path":out.relative_to(dest).as_posix(),"bytes":out.stat().st_size,"sha256":hashlib.sha256(out.read_bytes()).hexdigest()}
        if out.suffix.lower() in (".png",".tiff",".tif"):
            with Image.open(out) as im:
                dpi=normalized_dpi(im.info.get("dpi",(0,0)))
                expected=600 if out.suffix.lower()==".png" else 1000
                if min(dpi)<expected-1:raise ValueError(f"Insufficient DPI: {out} {dpi}")
                rec.update(pixels=list(im.size),dpi=dpi)
        if out.stat().st_size>=95_000_000:raise ValueError(f"Large result requires separate archival asset: {out}")
        manifest.append(rec)
    if not (target/"summary.json").exists():raise ValueError(f"Missing summary: {exp}")
    for p in (target/"summary.json",):
        json.loads(p.read_text(encoding="utf-8"))
    figures={p.stem for p in target.glob("*.pdf")}
    if not figures:raise ValueError(f"No PDF figure: {exp}")
    for stem in figures:
        for ext in (".png",".tiff"):
            if not (target/(stem+ext)).is_file():raise ValueError(f"Missing figure format: {stem+ext}")
    method=source/"docs"/(exp+".md")
    if method.exists():
        out=target/"methodology.md";shutil.copy2(method,out)
        manifest.append({"path":out.relative_to(dest).as_posix(),"bytes":out.stat().st_size,"sha256":hashlib.sha256(out.read_bytes()).hexdigest()})
if not manifest:raise ValueError("No experiment results")
for exp in ("exp01","exp02a","exp02b","exp02c","exp03","exp04","exp05","exp05b","exp06","exp06b"):
    if not (dest/exp).is_dir():raise ValueError(f"Missing required experiment {exp}")
for name in ("README.md","requirements.txt"):
    original=source/("manuscript/README.md" if name=="README.md" else name)
    out=dest/name;shutil.copy2(original,out)
    manifest.append({"path":name,"bytes":out.stat().st_size,"sha256":hashlib.sha256(out.read_bytes()).hexdigest()})
metadata={"source_commit":os.environ["GITHUB_SHA"],"workflow_run_id":os.environ["GITHUB_RUN_ID"],"run_attempt":os.environ["GITHUB_RUN_ATTEMPT"],"note":"No raw source files; inventory sample values redacted. Generated results and figures require source attribution and rights review before external publication.","files":manifest}
(dest/"manifest.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
print(f"Verified and staged {len(manifest)} manuscript files")
