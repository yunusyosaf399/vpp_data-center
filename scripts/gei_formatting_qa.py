#!/usr/bin/env python3
"""Internal v0.7 formatting preflight; never changes scientific values or releases a submission."""
import argparse, hashlib, json, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from PIL import Image
import fitz
P=argparse.ArgumentParser()
P.add_argument("--out",type=Path,required=True)
P.add_argument("--figures",type=Path,required=True)
P.add_argument("--revisions",type=Path,required=True)
a=P.parse_args()
out=a.out.resolve(); qa=out/"formatting_qa";qa.mkdir(exist_ok=True)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(cmd):return subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=180)
def convert(path, dest, fmt, profile):
    dest.mkdir(parents=True,exist_ok=True)
    run(["libreoffice","-env:UserInstallation="+profile.as_uri(),"--headless","--convert-to",fmt,"--outdir",str(dest),str(path)])
    target=dest/(path.stem+"."+fmt.split(":")[0])
    if not target.is_file() or not target.stat().st_size:raise RuntimeError("Conversion failed: "+str(path))
    return target
def xmlval(element, path, attr="w:val"):
    nodes=element.xpath(path)
    return nodes[0].get(qn(attr)) if nodes else None
def pt(value):
    return value.pt if value is not None else None
def inventory(doc):
    return {"sections":[{"width_pt":pt(s.page_width),"height_pt":pt(s.page_height),"left_pt":pt(s.left_margin),"right_pt":pt(s.right_margin),"top_pt":pt(s.top_margin),"bottom_pt":pt(s.bottom_margin),"columns":int(s._sectPr.find(qn("w:cols")).get(qn("w:num"),"1")) if s._sectPr.find(qn("w:cols")) is not None else 1} for s in doc.sections],
    "styles":[{"name":s.name,"font":s.font.name,"size_pt":s.font.size.pt if s.font.size else None,"bold":s.font.bold,"italic":s.font.italic,"alignment":xmlval(s.element,"./w:pPr/w:jc"),"space_after_pt":s.paragraph_format.space_after.pt if s.paragraph_format.space_after is not None else None,"line_spacing":xmlval(s.element,"./w:pPr/w:spacing","w:line"),"line_rule":xmlval(s.element,"./w:pPr/w:spacing","w:lineRule")} for s in doc.styles if s.type==1],
    "used_styles":sorted(set(p.style.name for p in doc.paragraphs if p.text.strip())),
    "paragraph_samples":[{"style":p.style.name,"paragraph_index":i,"alignment":xmlval(p._p,"./w:pPr/w:jc"),"direct_runs":[{"font":r.font.name,"size_pt":r.font.size.pt if r.font.size else None,"bold":r.bold} for r in p.runs[:3]]} for i,p in enumerate(doc.paragraphs) if p.text.strip()][:40]}
manifest=json.loads((out/"build_manifest.json").read_text())
assert manifest["edition"]=="v0.7 compact"
for name,h in manifest["files"].items():assert digest(out/name)==h,name
mapping=json.loads((out/"artwork_numbering.json").read_text())
names={int(p.name[3:5]):p for p in a.figures.glob("Fig*.png")}
names[6]=a.revisions/"exp11a/47618045687-1/exp11a_corrected_benchmark.png"
names[9]=out/"factorial_artwork/Fig09_factorial.png"
names[10]=out/"factorial_artwork/Fig10_robustness_three_references.png"
art=out/"numbered_artwork";art.mkdir(exist_ok=True)
artwork={}
for field in ("original_main_figures","original_supplementary_figures"):
    for n,label in mapping[field].items():
        src=names[int(n)]; dest=art/("Fig"+label+".png")
        shutil.copyfile(src,dest)
        with Image.open(dest) as im:
            dpi=im.info.get("dpi",(0,0)); assert min(dpi)>=599,(dest,dpi)
            artwork[label]={"original":int(n),"sha256":digest(dest),"pixels":list(im.size),"dpi":list(dpi)}
        assert digest(src)==digest(dest)
def audit_doc(path, figs, tables, equations=None):
    d=Document(path)
    text=[p.text for p in d.paragraphs]
    caps=[m.group(1) for t in text if (m:=re.match(r"^Fig\. (S?\d+)\.",t))]
    tc=[m.group(1) for t in text if (m:=re.match(r"^(?:Supplementary )?Table (S?\d+)\.",t))]
    assert len(d.inline_shapes)==len(figs) and caps==figs,(path,caps)
    assert len(d.tables)==len(tables) and tc==tables,(path,tc)
    embedded=[]
    for p in d.paragraphs:
        for b in p._p.xpath(".//a:blip"):
            rel=b.get(qn("r:embed"));embedded.append(hashlib.sha256(d.part.related_parts[rel].blob).hexdigest())
    assert embedded==[artwork[x]["sha256"] for x in figs]
    if equations is not None:assert len(d._element.xpath(".//m:oMath"))==equations
    assert not d.core_properties.author and not d.core_properties.last_modified_by
    assert not re.search(r"github\.com/yunusyosaf399|pshafiq941|yunusyosaf@gmail", "\n".join(text),re.I)
    return {"figures":caps,"tables":tc,"editable_math":len(d._element.xpath(".//m:oMath")),"metadata_author_blank":True,"embedded_artwork_hashes_match":True,"layout":inventory(d)["sections"]}
main=out/"GEI_anonymous_manuscript.docx";supp=out/"GEI_supplementary_tables.docx"
report={"status":"INTERNAL REVIEW ONLY; no submission clearance","source_hashes_verified":True,"artwork":artwork}
report["main"]=audit_doc(main,["1","2","3","4"],["1","2","3"],9)
report["supplement"]=audit_doc(supp,["S"+str(i) for i in range(1,7)],["S"+str(i) for i in range(1,9)])
paras=[p.text for p in Document(main).paragraphs];ix=paras.index("References")
refs=[int(m.group(1)) for t in paras[ix+1:] if (m:=re.match(r"^\[(\d+)\]",t))]
cited={int(n) for t in paras[:ix] for g in re.findall(r"\[([\d, ]+)\]",t) for n in re.findall(r"\d+",g)}
assert refs==list(range(1,17)) and cited==set(refs),(refs,cited)
report["references"]={"numbering":refs,"all_cited":True,"external_metadata_verification":"not performed by this check"}
with tempfile.TemporaryDirectory() as td:
    tmp=Path(td);profile=tmp/"profile"
    probe=json.loads((out/"template_probe.json").read_text())
    inventories=[]
    for i,r in enumerate(probe["results"]):
        try:
            if not r.get("valid_word_signature"):raise RuntimeError("Earlier probe did not retrieve valid Word")
            source=tmp/("template-"+str(i)+".doc")
            run(["curl","--fail","--location","--max-time","45","--silent","--show-error","--output",str(source),r["url"]])
            assert digest(source)==r["sha256"],"Template changed since probe"
            converted=convert(source,tmp,"docx",profile)
            info=inventory(Document(converted))
            inventories.append({"url":r["url"],"sha256":digest(source),"inventory":info})
        except Exception as e:
            inventories.append({"url":r["url"],"error":str(e)})
    # Publisher example text and bytes are not retained; retain only style metadata.
    for entry in inventories:
        if "inventory" in entry:
            pass  # samples contain only formatting attributes, never publisher text
    (qa/"template_style_inventory.json").write_text(json.dumps(inventories,indent=2))
    report["template"]={"inspected_style_metadata":sum("inventory" in x for x in inventories),"status":"STYLE INVENTORY AVAILABLE" if any("inventory" in x for x in inventories) else "BLOCKED: template style extraction failed","applied":False,"reason":"Manual reconciliation of legacy sample styles with current single-column guidance required; no silent formatting guesses."}
    report["rendered"]={}
    for path in (main,supp):
        pdf=convert(path,qa,"pdf",profile)
        with fitz.open(pdf) as doc:
            pages=[]
            for i,page in enumerate(doc,1):
                pix=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)
                dest=qa/(path.stem+"-page-"+str(i).zfill(2)+".png");pix.save(dest)
                blocks=page.get_text("blocks")
                outside=[b[:4] for b in blocks if b[0]<-1 or b[1]<-1 or b[2]>page.rect.width+1 or b[3]>page.rect.height+1]
                pages.append({"page":i,"sha256":digest(dest),"text_chars":len(page.get_text()),"out_of_page_blocks":outside})
            assert pages
            report["rendered"][path.name]={"pages":pages,"visual_signoff":"pending human inspection of every page; automated extraction is not visual signoff"}
    # OMML presence alone does not establish visible math in the PDF.
    # LibreOffice Math must be installed. Report extraction evidence, and
    # retain review artifacts even if rendering is blocked.
    labels={}
    with fitz.open(qa/(main.stem+".pdf")) as pdf:
        for i,page in enumerate(pdf,1):
            for line in page.get_text().splitlines():
                m=re.search(r"\(\s*([1-9])\s*\)\s*$",line.strip())
                if m and len(line)<160:
                    labels.setdefault(m[1],[]).append({"page":i,"line":line[:160]})
    missing=[str(i) for i in range(1,10) if str(i) not in labels]
    report["rendered_equations"]={"label_candidates":labels,"missing_labels":missing,"status":"BLOCKED: missing equation labels in PDF extraction" if missing else "All nine labels detected; visual verification still required"}
    # Keep rendered pages and PDF review copies; do not retain publisher template.
(qa/"preflight.json").write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k not in ("artwork","rendered")},indent=2))
print("Rendered page counts:",{k:len(v["pages"]) for k,v in report["rendered"].items()})
