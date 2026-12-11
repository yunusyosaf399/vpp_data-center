#!/usr/bin/env python3
"""Build a curated internal author-review package from immutable v0.8.1.
Registry metadata is evidence for author review, never auto-applied to the manuscript.
"""
import argparse, hashlib, json, re, shutil, time, urllib.request, urllib.parse, zipfile
from pathlib import Path
from datetime import datetime, timezone
from docx import Document
P=argparse.ArgumentParser()
P.add_argument("--baseline",type=Path,required=True)
P.add_argument("--out",type=Path,required=True)
P.add_argument("--docs",type=Path,required=True)
a=P.parse_args(); src=a.baseline; out=a.out; out.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def copy(rel, target):
    dest=out/target;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src/rel,dest)
    assert sha(dest)==sha(src/rel),rel
manifest=json.loads((src/"build_manifest.json").read_text())
assert manifest["formatting_edition"]=="v0.8.1"
for n,h in manifest["files"].items():assert sha(src/n)==h,n
qa=json.loads((src/"formatting_qa/preflight.json").read_text())
assert qa["source_hashes_verified"] and qa["rendered_equations"]["missing_labels"]==[]
assert qa["main"]["embedded_artwork_hashes_match"] and qa["supplement"]["embedded_artwork_hashes_match"]
for label, rec in qa["artwork"].items():
    name="Fig"+label+".png"
    assert sha(src/"numbered_artwork"/name)==rec["sha256"]
    copy("numbered_artwork/"+name,"01_ANONYMOUS_REVIEW/artwork/"+name)
assert len(qa["artwork"])==10
for n in ("GEI_anonymous_manuscript","GEI_supplementary_tables"):
    copy(n+".docx","01_ANONYMOUS_REVIEW/"+n+".docx")
    copy("formatting_qa/"+n+".pdf","03_INTERNAL_QA/"+n+".pdf")
for n in ("GEI_title_page","GEI_author_declarations","GEI_cover_letter","GEI_highlights","GEI_rights_requests"):
    copy(n+".docx","02_AUTHOR_ONLY/"+n+".docx")
for rel in ("build_manifest.json","artwork_numbering.json","GEI_V08_FORMATTING_COMPARISON.json","formatting_qa/preflight.json"):
    copy(rel,"03_INTERNAL_QA/"+Path(rel).name)
for n in ("GEI_V081_REFERENCE_AND_AUTHOR_REVIEW.md","GEI_V06_SUBMISSION_GATE_2026-12-10.md"):
    shutil.copyfile(a.docs/n,out/"03_INTERNAL_QA"/n)
# Read references directly from the archived Word file.
doc=Document(src/"GEI_anonymous_manuscript.docx")
paras=[p.text for p in doc.paragraphs]; idx=paras.index("References")
refs=[(int(m.group(1)),t) for t in paras[idx+1:] if (m:=re.match(r"^\[(\d+)\]",t))]
assert [n for n,t in refs]==list(range(1,17))
def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"GEI-reference-audit/1.0 (research bibliography verification)","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=15) as f:return json.load(f)
def norm(t):return "".join(c.lower() for c in t if c.isalnum())
records=[]
for n,t in refs:
    row={"ref":n,"manuscript_record":t,"status":"UNVERIFIED"}
    match=re.search(r"https://doi\.org/(10\.\S+)",t)
    if not match:
        row.update(status="MANUAL_SOURCE",note="SMARD official source or PMLR proceedings; see human-readable audit")
        records.append(row);continue
    doi=match[1].rstrip(".");row["doi"]=doi
    try:
        if doi.lower().startswith("10.6084/"):
            url="https://api.datacite.org/dois/"+urllib.parse.quote(doi,safe="")
            m=fetch(url)["data"]["attributes"]
            title=m["titles"][0]["title"]
            meta={"doi":m["doi"],"title":title,"year":m.get("publicationYear"),"creators":m.get("creators"),"publisher":m.get("publisher"),"rights":m.get("rightsList")}
        else:
            url="https://api.crossref.org/works/"+urllib.parse.quote(doi,safe="")
            m=fetch(url)["message"];title=m["title"][0]
            meta={k:m.get(k) for k in ("DOI","title","author","container-title","volume","issue","page","article-number","published","published-online","published-print","type")}
        row["registry_url"]=url;row["metadata"]=meta
        row["status"]="TITLE_MATCH" if norm(title) in norm(t) else "REVIEW_TITLE"
    except Exception as e:row.update(status="REGISTRY_UNAVAILABLE",error=str(e)[:300])
    records.append(row);time.sleep(.25)
report={"checked_utc":datetime.now(timezone.utc).isoformat(),"baseline_archive":"e244231e182a60975234f4ac04153c587299d89b","scope":"Registry retrieval and normalized title comparison; not full author/volume verification or rights clearance. Missing records are not evidence of invalid DOI.","records":records}
(out/"03_INTERNAL_QA/registry_reference_audit.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
(out/"READ_FIRST.md").write_text("""# GEI internal author-review package — v0.8.1

HOLD: not submission-cleared. Do not upload this complete package to the journal or share externally until permissions and author approval are obtained.

01_ANONYMOUS_REVIEW: main and supplement Word documents, ten separately numbered 600-DPI artwork files. These are candidate review files, not approved submission materials.
02_AUTHOR_ONLY: title page, cover letter, highlights, declarations and unsent permission requests. Verify all author-specific information.
03_INTERNAL_QA: immutable provenance, PDF previews, reference audit and submission hold report. Contains identity-bearing repository information; exclude from blind review.

No raw GPU or market datasets, publisher template bytes or simulation reruns are included. Manuscript and figures are copied byte-for-byte from the pinned archive. Registry metadata is not automatically applied. Remaining gates: final bibliography approval, independent scientific review, editorial AI-policy clarification, dataset rights, template deviations and author approval.
""")
files={str(p.relative_to(out)):sha(p) for p in sorted(out.rglob("*")) if p.is_file()}
(out/"PACKAGE_SHA256.json").write_text(json.dumps(files,indent=2))
print("Registry statuses:",{s:sum(r["status"]==s for r in records) for s in sorted({r["status"] for r in records})})
print("Packaged files:",len(files)+1)
