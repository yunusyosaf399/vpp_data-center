"""Read-only source provenance audit, no scientific rerun or raw redistribution.

Compare checked-out Git LFS pointers with frozen EXP01 inventory; compare the
official Figshare download's CSV byte hashes with frozen GPU input hashes.
A matching hash demonstrates content identity, not a legal determination.
"""
import argparse, hashlib, json, os, re, shutil, tempfile, urllib.request, zipfile
from collections import Counter
from pathlib import Path

RUN="47480627524-1"
FROZEN="9efc097165f3909cae6055bc184035b26b9d73ed"
FILE_ID=62953543
URL=f"https://figshare.com/ndownloader/files/{FILE_ID}"
API="https://api.figshare.com/v2/articles/31654879/versions/1"
GPU="High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare/"
SMARD="smard/"

def digest(stream):
    h=hashlib.sha256(); n=0
    for block in iter(lambda:stream.read(1024*1024),b""):
        h.update(block);n+=len(block)
    return h.hexdigest(),n

def filehash(path):
    with path.open("rb") as f:return digest(f)

def pointer_or_bytes(path):
    # Git LFS checkout disabled. Read pointer metadata, not remote objects.
    with path.open("rb") as f:header=f.read(1024)
    if header.startswith(b"version https://git-lfs.github.com/spec/v1"):
        m=re.search(rb"(?m)^oid sha256:([a-f0-9]{64})$",header)
        n=re.search(rb"(?m)^size ([0-9]+)$",header)
        if not m or not n:raise ValueError("Malformed LFS pointer")
        return m[1].decode(),int(n[1]),"lfs_pointer"
    h,n=filehash(path)
    return h,n,"actual_bytes"

def zip_scan(path,depth=0,prefix=""):
    """Read ZIP members without extracting raw CSVs to persistent storage."""
    entries=[]; licenses=[]
    if depth>2:raise ValueError("Unexpected archive nesting")
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            if i.is_dir():continue
            name=prefix+i.filename
            lower=i.filename.lower()
            if lower.endswith(".csv"):
                with z.open(i) as f:h,n=digest(f)
                entries.append({"member":name,"sha256":h,"bytes":n})
            elif lower.endswith(".zip"):
                # Nested ZIP needs seekable storage, only in a temporary directory.
                with tempfile.TemporaryDirectory() as td:
                    q=Path(td)/"nested.zip"
                    with z.open(i) as f,q.open("wb") as w:shutil.copyfileobj(f,w)
                    a,b=zip_scan(q,depth+1,name+"::");entries.extend(a);licenses.extend(b)
            elif re.search(r"(^|/)(license|licence|copying)([.][^/]*)?$",lower) and i.file_size<1_000_000:
                with z.open(i) as f:s=f.read().decode("utf-8",errors="replace")
                h=hashlib.sha256(s.encode()).hexdigest()
                # No license text or raw contents in report.
                label=("CC BY-NC-ND" if "noncommercial-noderivatives" in s.lower() or "by-nc-nd" in s.lower()
                       else "CC BY" if "creative commons attribution 4.0" in s.lower() or "cc by 4.0" in s.lower() else "unclassified")
                licenses.append({"member":name,"detected_label":label,"decoded_text_sha256":h})
    return entries,licenses

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--download",type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    m=json.loads((a.archive/"manifest.json").read_text())
    assert m["source_commit"]==FROZEN and str(m["workflow_run_id"])==RUN.split("-")[0]
    invpath=a.archive/"exp01/inventory.json"
    rec=next(r for r in m["files"] if r["path"]=="exp01/inventory.json")
    assert filehash(invpath)==(rec["sha256"],rec["bytes"])
    inventory=json.loads(invpath.read_text())
    target=[r for r in inventory if r["path"].startswith((GPU,SMARD))]
    assert len(target)==104
    checked=[]
    for r in target:
        f=a.source/r["path"]
        h,n,kind=pointer_or_bytes(f)
        checked.append({"path":r["path"],"frozen_sha256":r["sha256"],"frozen_bytes":r["bytes"],"check":kind,"matches":h==r["sha256"] and n==r["bytes"]})
    gpu=[r for r in target if r["path"].startswith(GPU)]
    market=[r for r in target if r["path"].startswith(SMARD)]
    assert len(gpu)==95 and len(market)==9
    report={"frozen_source_commit":FROZEN,"frozen_run":RUN,"inventory_sha256":rec["sha256"],"repository_identity_checks":checked,"repository_match_count":sum(r["matches"] for r in checked),"repository_path_count":len(checked),"gpu_paths":len(gpu),"gpu_unique_hashes":len({r["sha256"] for r in gpu}),"market_paths":len(market),"figshare_file_id":FILE_ID,"figshare_download_url":URL,"figshare_comparison":"not_completed","version_api_status":"not_checked","limitations":["LFS pointer identity is not a new verification of remote LFS object availability.","A matching hash identifies identical bytes; it does not resolve conflicting rights notices or establish permission.","SMARD upstream bytes were not redownloaded; only frozen project source identity is checked.","No new source CSV, archive, or derived trace is published by this audit."]}
    def save(): (a.out/"provenance_report.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    save()
    # Optional version-specific API check. Figshare API migration may make this inaccessible.
    try:
        req=urllib.request.Request(API,headers={"User-Agent":"Research-provenance-audit/1.0"})
        with urllib.request.urlopen(req,timeout=20) as f:v=json.load(f)
        license=v.get("license")
        ids=[int(x["id"]) for x in v.get("files",[])]
        report.update(version_api_status="retrieved",api_version=v.get("version"),api_doi=v.get("doi"),api_license=license,version_file_ids=ids,download_id_in_version=FILE_ID in ids)
    except Exception as e:report.update(version_api_status="unavailable",version_api_error=type(e).__name__+": "+str(e)[:300])
    save()
    if not a.download.is_file():
        report["figshare_comparison"]="download_unavailable";save();return
    try:
        h,n=filehash(a.download);report.update(figshare_archive_sha256=h,figshare_archive_bytes=n)
        entries,licenses=zip_scan(a.download)
        hashes={(r["sha256"],r["bytes"]) for r in entries}
        matching=[r for r in gpu if (r["sha256"],r["bytes"]) in hashes]
        unique={(r["sha256"],r["bytes"]) for r in gpu}
        node=[r for r in gpu if "/Node_Dataset/" in r["path"]]
        node_unique={(r["sha256"],r["bytes"]) for r in node}
        report.update(figshare_comparison="completed",figshare_csv_member_count=len(entries),figshare_unique_csv_hashes=len(hashes),figshare_embedded_license_notices=licenses,
            gpu_matching_paths=len(matching),gpu_matching_unique_hashes=len(unique&hashes),gpu_unique_hashes_expected=len(unique),
            node_matching_unique_hashes=len(node_unique&hashes),node_unique_hashes_expected=len(node_unique),
            unmatched_gpu_paths=[{"path":r["path"],"sha256":r["sha256"]} for r in gpu if (r["sha256"],r["bytes"]) not in hashes],
            all_gpu_bytes_identical=unique<=hashes,all_node_bytes_identical=node_unique<=hashes)
    except Exception as e:report.update(figshare_comparison="archive_scan_failed",archive_scan_error=type(e).__name__+": "+str(e)[:300])
    save()
    print(json.dumps({k:v for k,v in report.items() if k not in ("repository_identity_checks","unmatched_gpu_paths")},indent=2))
    assert report["repository_match_count"]==len(checked),"Frozen source identity discrepancy"
if __name__=="__main__":main()
