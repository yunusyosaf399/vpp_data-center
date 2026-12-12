#!/usr/bin/env python3
"""GEI v0.9: narrowly scoped evidence-backed editorial patch; no experiment reruns."""
import argparse,csv,hashlib,io,json,math,re,shutil,statistics,subprocess,tempfile,zipfile
from pathlib import Path
from lxml import etree as ET
import fitz
P=argparse.ArgumentParser()
for n in ("baseline","frozen","revisions","out"):P.add_argument("--"+n,type=Path,required=True)
P.add_argument("--figshare",type=Path,required=True)
a=P.parse_args()
out=a.out.resolve();src=a.baseline.resolve()
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def load(p):return json.loads(p.read_text(encoding="utf-8"))
def save(p,obj):p.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding="utf-8")
def verify(root,manifest,rel):
    rec=next(r for r in manifest["files"] if r["path"]==rel)
    p=root/rel
    assert sha(p)==rec["sha256"] and p.stat().st_size==rec["bytes"],rel
    return p
old=load(src/"PACKAGE_SHA256.json")
for n,h in old.items():assert sha(src/n)==h,n
shutil.copytree(src,out,dirs_exist_ok=True)
qa=out/"03_INTERNAL_QA"; main=out/"01_ANONYMOUS_REVIEW/GEI_anonymous_manuscript.docx"
base=qa/"V081_BASELINE";base.mkdir()
for name in ("build_manifest.json","preflight.json","GEI_V08_FORMATTING_COMPARISON.json"):
    (qa/name).rename(base/name)
# Check frozen source inventory and per-session diagnostic records.
mf=load(a.frozen/"manifest.json")
assert mf["source_commit"]=="9efc097165f3909cae6055bc184035b26b9d73ed"
inventory={r["path"]:r for r in load(verify(a.frozen,mf,"exp01/inventory.json"))}
with verify(a.frozen,mf,"exp02a/node_gpu_metrics.csv").open(newline="",encoding="utf-8") as f: rows=list(csv.DictReader(f))
summary=load(verify(a.frozen,mf,"exp02a/summary.json"))
assert len(rows)==summary["node_sessions"]==32
assert sum(int(r["cpu_valid_samples"]) for r in rows)==summary["cpu_valid_samples_total"]==0
assert sum(int(r["samples"]) for r in rows)==1440000
fields=["cpu_utilization_percent","cpu_freq_MHz","cpu_power_W","cpu_temp_C"]
selected={}
for r in rows:
    inv=inventory[r["path"]]
    assert set(fields).issubset(inv["headers"])
    assert int(r["samples"])==inv["rows"]
    selected[inv["sha256"]]=r
assert len(selected)==32
cpu={"frozen_sessions":len(rows),"recorded_rows":sum(int(r["samples"]) for r in rows),"usable_cpu_power_samples":0,"all_selected_headers_contain":fields,"raw_recheck_status":"not completed","note":"CPU power was not usable in selected sessions; GPU-only power does not establish total IT power. Other CPU metrics were not used."}
# Independently scan version-specific official bytes if available; never archive raw CSVs.
def num(s):
    try:return math.isfinite(float(s.strip().replace(",","."))) and float(s.strip().replace(",","."))>=0
    except (ValueError,TypeError):return False
def scan(z,found,depth=0):
    assert depth<=2
    for m in z.infolist():
        if m.is_dir():continue
        if m.filename.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(z.read(m))) as nested:scan(nested,found,depth+1)
        elif m.filename.lower().endswith(".csv"):
            raw=z.read(m);h=hashlib.sha256(raw).hexdigest()
            if h not in selected or h in found:continue
            r=selected[h];inv=inventory[r["path"]]
            assert len(raw)==inv["bytes"]
            decoded=None
            for enc in ("utf-8-sig","cp1252","utf-16"):
                try:
                    decoded=raw.decode(enc)
                    sep=csv.Sniffer().sniff(decoded[:16384],delimiters=",;\t").delimiter
                    reader=csv.DictReader(io.StringIO(decoded),delimiter=sep)
                    if set(fields).issubset(reader.fieldnames or []):break
                except (UnicodeError,csv.Error):continue
            else:raise ValueError("CSV schema not parsed: "+m.filename)
            counts={k:0 for k in fields};n=0
            for row in reader:
                n+=1
                for k in fields:counts[k]+=int(num(row.get(k) or ""))
            assert n==int(r["samples"])
            found[h]={"sha256":h,"rows":n,"valid_nonnegative_finite":counts}
if a.figshare.is_file():
    try:
        assert sha(a.figshare)=="c0ccebea568612f5445b70c3baa7ce659935a949e5cc8f345a0af907739fa6f3","Figshare archive hash changed"
        found={}
        with zipfile.ZipFile(a.figshare) as z:scan(z,found)
        assert len(found)==32
        totals={k:sum(r["valid_nonnegative_finite"][k] for r in found.values()) for k in fields}
        assert totals["cpu_power_W"]==0
        cpu.update(raw_recheck_status="32 byte-identical sessions rescanned",raw_valid_counts=totals,raw_sessions=list(found.values()))
    except Exception as e:
        cpu.update(raw_recheck_status="blocked; frozen diagnostic evidence retained",raw_recheck_error=str(e))
save(qa/"GEI_V09_CPU_AUDIT.json",cpu)
# Recompute key headline comparisons from archived summary rows, not optimization reruns.
broot=a.revisions/"exp11b/47619719920-1";croot=a.revisions/"exp11c/47626671761-1"
b=load(verify(broot,load(broot/"manifest.json"),"summary.json"))
c=load(verify(croot,load(croot/"manifest.json"),"summary.json"))
assert b["frozen_archive_commit"]==c["frozen_archive_commit"]=="8a7526f548bb09a0136576e3dca831c9fef17e82"
assert b["selected_policy"]==c["selected_policy"]=="day_ramp_high"
assert b["it_capacity_kw"]==c["it_capacity_kw"]==440
assert len(b["test_results"])==120 and len(c["results"])==288
def group(data,p,g,f):
    return [r for r in data if r["policy"]==p and r["grid_limit_kw"]==g and r["flex_fraction"]==f]
def agg(rows):
    return {"n":len(rows),"feasible":sum(r["feasible"] for r in rows),"shortage_mwh":sum(r["unserved_mwh"] for r in rows),"cost_eur":sum(r["objective_eur"] for r in rows) if all(r["feasible"] for r in rows) else None,"mean_p95_ramp":statistics.mean(r["p95_abs_ramp_kw_h"] for r in rows)}
g={name:agg(group(b["test_results"],p,600,f)) for name,p,f in [("fixed_cost","day_cost",0),("flex_cost","day_cost",.3),("fixed_ramp","day_ramp_high",0),("flex_ramp","day_ramp_high",.3)]}
assert all(x["n"]==x["feasible"]==4 for x in g.values())
pct=lambda x,y:100*(x/y-1)
contrasts={k:{"cost_pct":pct(g["flex_ramp"]["cost_eur"],g[k]["cost_eur"]),"ramp_pct":pct(g["flex_ramp"]["mean_p95_ramp"],g[k]["mean_p95_ramp"])} for k in ("fixed_cost","flex_cost","fixed_ramp")}
expected={"fixed_cost":(-8.39,-57.63),"flex_cost":(3.26,-77.12),"fixed_ramp":(-10.12,31.18)}
for k,(x,y) in expected.items():
    assert round(contrasts[k]["cost_pct"],2)==x and round(contrasts[k]["ramp_pct"],2)==y
limits={}
for label,data,n in [("73_day",b["test_results"],4),("28_day",c["results"],24)]:
    limits[label]={}
    for f in (.1,.3):
        q=[agg(group(data,p,350,f)) for p in ("day_cost","day_ramp_high")]
        assert all(r["n"]==n for r in q)
        limits[label][str(f)]=q
assert [r["feasible"] for r in limits["73_day"]["0.1"]]==[2,3]
assert [r["feasible"] for r in limits["73_day"]["0.3"]]==[0,0]
assert [r["feasible"] for r in limits["28_day"]["0.1"]]==[10,24]
assert [r["feasible"] for r in limits["28_day"]["0.3"]]==[0,22]
# Reconstruct all three contrasts from result rows: archived pairs contain
# only the original two reference policies.
key=lambda r:(r["seed"],r["profile"],r["case"])
candidate={key(r):r for r in group(c["results"],"day_ramp_high",600,.3)}
assert len(candidate)==24
rob={}
for label,p,f in [("fixed_it_cost_only","day_cost",0),("matched_flex_cost_only","day_cost",.3),("fixed_it_ramp_aware","day_ramp_high",0)]:
    baseline={key(r):r for r in group(c["results"],p,600,f)}
    assert set(baseline)==set(candidate)
    v=[]
    for k,r in candidate.items():
        ref=baseline[k]
        assert r["feasible"] and ref["feasible"]
        v.append((pct(r["objective_eur"],ref["objective_eur"]),pct(r["p95_abs_ramp_kw_h"],ref["p95_abs_ramp_kw_h"])))
    rob[label]={"n":len(v),"both_improve":sum(x<0 and y<0 for x,y in v),"mean_cost_pct":statistics.mean(x for x,y in v),"mean_ramp_pct":statistics.mean(y for x,y in v)}
assert len(rob)==3 and sorted(x["both_improve"] for x in rob.values())==[0,1,21]
save(qa/"GEI_V09_HEADLINE_CHECK.json",{"status":"summary arithmetic checked; not independent simulation or human approval","600kw_groups":g,"600kw_contrasts":contrasts,"350kw_feasibility":limits,"robustness_600kw":rob})
# Exact authorized text replacements, backed by the pinned registry audit.
reg={r["ref"]:r for r in load(qa/"registry_reference_audit.json")["records"]}
for n,v,yr,page in [(8,"374",2027,"118451"),(9,"427",2027,"128836"),(15,"24",2026,"100322")]:
    rr=reg[n];m=rr["metadata"];assert rr["status"]=="TITLE_MATCH" and m["volume"]==v and m["page"]==page and m["published"]["date-parts"][0][0]==yr
patches=[
("CPU measurements are unavailable.","Usable CPU power measurements were unavailable in the selected node sessions."),
("unavailable CPU data","unavailable CPU power measurements"),
("Energy and Buildings 2026;118451.","Energy and Buildings 2027;374:118451."),
("Applied Energy, article 128836, available online 2026.","Applied Energy 2027;427:128836."),
("Advances in Applied Energy 2026;100322.","Advances in Applied Energy 2026;24:100322.")]
NS={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main","m":"http://schemas.openxmlformats.org/officeDocument/2006/math"}
with zipfile.ZipFile(main) as z:
    members={i.filename:z.read(i) for i in z.infolist()}
    infos=z.infolist()
root=ET.fromstring(members["word/document.xml"])
paras=root.xpath("./w:body/w:p",namespaces=NS)
def nodes(p):return p.xpath(".//w:t",namespaces=NS)
def ptext(p):return "".join(t.text or "" for t in nodes(p))
before=[ptext(p) for p in paras]
changes=[]
for oldtext,newtext in patches:
    hits=[i for i,p in enumerate(paras) if oldtext in ptext(p)]
    assert len(hits)==1,(oldtext,hits)
    i=hits[0];p=paras[i];t=ptext(p)
    assert t.count(oldtext)==1
    start=t.index(oldtext);end=start+len(oldtext);offset=0;inserted=False
    for node in nodes(p):
        s=node.text or "";lo=offset;hi=offset+len(s);offset=hi
        if lo>=end or hi<=start:continue
        left=s[:max(0,start-lo)];right=s[max(0,end-lo):] if hi>end else ""
        node.text=left+(newtext if not inserted else "")+right;inserted=True
        if node.text.startswith(" ") or node.text.endswith(" "):node.set("{http://www.w3.org/XML/1998/namespace}space","preserve")
    assert ptext(p)==t.replace(oldtext,newtext,1)
    changes.append({"paragraph":i,"before":oldtext,"after":newtext})
after=[ptext(p) for p in paras];expected_text=before.copy()
for ch in changes:expected_text[ch["paragraph"]]=expected_text[ch["paragraph"]].replace(ch["before"],ch["after"],1)
assert after==expected_text
orig=ET.fromstring(members["word/document.xml"])
# Strong regression: all XML outside modified text runs is identical.
changed={ch["paragraph"] for ch in changes}
for tree in (orig,):
    oldparas=tree.xpath("./w:body/w:p",namespaces=NS)
    for i in changed:
        for t in nodes(oldparas[i]):t.text="";t.attrib.pop("{http://www.w3.org/XML/1998/namespace}space",None)
newxml=ET.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True)
for i in changed:
    for t in nodes(paras[i]):t.text="";t.attrib.pop("{http://www.w3.org/XML/1998/namespace}space",None)
assert ET.tostring(orig,method="c14n")==ET.tostring(root,method="c14n"),"Unexpected XML changes"
tmp=main.with_suffix(".tmp")
with zipfile.ZipFile(tmp,"w") as z:
    for info in infos:z.writestr(info,newxml if info.filename=="word/document.xml" else members[info.filename])
tmp.replace(main)
with zipfile.ZipFile(main) as z:
    assert all(z.read(n)==raw for n,raw in members.items() if n!="word/document.xml")
    revised=ET.fromstring(z.read("word/document.xml"))
assert len(revised.xpath(".//m:oMath",namespaces=NS))==9
assert [ptext(p) for p in revised.xpath("./w:body/w:p",namespaces=NS)]==expected_text
# Render the revised manuscript; retain page previews as internal QA evidence.
pdf=qa/(main.stem+".pdf");pdf.unlink()
with tempfile.TemporaryDirectory() as td:
    subprocess.run(["libreoffice","-env:UserInstallation="+Path(td).as_uri(),"--headless","--convert-to","pdf","--outdir",str(qa),str(main)],check=True,timeout=180)
assert pdf.is_file()
renders=qa/"V09_PAGE_PREVIEWS";renders.mkdir()
pages=[];labels=set()
with fitz.open(pdf) as d:
    for i,p in enumerate(d,1):
        f=renders/f"main-page-{i:02}.png"
        p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).save(f)
        text=p.get_text()
        for line in text.splitlines():
            m=re.search(r"\(\s*([1-9])\s*\)\s*$",line.strip())
            if m and len(line)<160:labels.add(m[1])
        outside=[b[:4] for b in p.get_text("blocks") if b[0]<-1 or b[1]<-1 or b[2]>p.rect.width+1 or b[3]>p.rect.height+1]
        pages.append({"page":i,"sha256":sha(f),"out_of_page_blocks":outside})
assert labels==set("123456789"),labels
assert all(not p["out_of_page_blocks"] for p in pages)
report={"edition":"v0.9","baseline_archive":"179bb4b9df23b241f5db6e0851e964b0f952b039","changes":changes,"unchanged_xml_outside_authorized_text":True,"all_other_docx_zip_members_unchanged":True,"supplement_unchanged":sha(out/"01_ANONYMOUS_REVIEW/GEI_supplementary_tables.docx")==old["01_ANONYMOUS_REVIEW/GEI_supplementary_tables.docx"],"rendered_equations":sorted(labels),"pages":pages,"visual_signoff":"pending review of revised pages","submission":"HOLD"}
assert report["supplement_unchanged"]
save(qa/"GEI_V09_EDITORIAL_COMPARISON.json",report)
(out/"READ_FIRST.md").write_text("""# GEI v0.9 internal author-review candidate

HOLD: not submission-cleared. Do not send this complete package externally. The main manuscript has five narrowly scoped editorial replacements (three references, two CPU-power scope clarifications); no model, equation, figure, table or experimental result changed. Supporting author-only files and supplement are unchanged from v0.8.1. Prior QA reports under V081_BASELINE and other dated reports concern the earlier edition. See GEI_V09_EDITORIAL_COMPARISON.json, GEI_V09_CPU_AUDIT.json, and GEI_V09_HEADLINE_CHECK.json for new evidence. Rendered main pages require visual inspection; numerical review is summary-level, not a new independent simulation or human approval. Raw source archive is not included. Dataset rights, AI eligibility, full scientific verification, template deviations and author approvals remain unresolved.
""",encoding="utf-8")
for n,h in old.items():
    if n in ("READ_FIRST.md","01_ANONYMOUS_REVIEW/GEI_anonymous_manuscript.docx","03_INTERNAL_QA/GEI_anonymous_manuscript.pdf"):continue
    dest=out/n
    if not dest.exists():dest=base/Path(n).name
    assert sha(dest)==h,n
save(out/"PACKAGE_SHA256.json",{str(p.relative_to(out)):sha(p) for p in sorted(out.rglob("*")) if p.is_file() and p.name!="PACKAGE_SHA256.json"})
print(json.dumps({"cpu":cpu["raw_recheck_status"],"contrasts":contrasts,"pages":len(pages),"changes":changes},indent=2))
