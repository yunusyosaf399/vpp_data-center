#!/usr/bin/env python3
"""Apply a conservative single-column, template-informed v0.8 review style.
Compare scientific content against the immutable v0.7 Word archive.
No template sample text, author data, or scientific claims are added.
"""
import argparse, hashlib, json, re
from pathlib import Path
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
P=argparse.ArgumentParser()
P.add_argument("--out",type=Path,required=True)
P.add_argument("--baseline",type=Path,required=True)
a=P.parse_args()
out=a.out.resolve(); baseline=a.baseline.resolve()
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
old=json.loads((baseline/"build_manifest.json").read_text())
manifest=json.loads((out/"build_manifest.json").read_text())
assert old["edition"]==manifest["edition"]=="v0.7 compact"
assert old["checks"]==manifest["checks"],"Regenerated source structure differs"
for field in ("run","archive_commit","figure_commit","revision_sources"):
    assert old[field]==manifest[field],field
assert json.loads((baseline/"artwork_numbering.json").read_text())==json.loads((out/"artwork_numbering.json").read_text())
# Only apply styles when the retrieved KeAi file is the same one actually inspected.
inventory=json.loads((baseline/"formatting_qa/template_style_inventory.json").read_text())
probe=json.loads((out/"template_probe.json").read_text())
template=inventory[0]
assert template["sha256"]==probe["results"][0]["sha256"],"Publisher template changed; review first"
normal=next(s for s in template["inventory"]["styles"] if s["name"]=="Normal")
sec0=template["inventory"]["sections"][0]
assert normal["font"]=="Times New Roman" and normal["size_pt"]==10.5 and normal["alignment"]=="both"
assert abs(sec0["left_pt"]-51.05)<.1 and abs(sec0["right_pt"]-51.05)<.1
def tree_signature(node):
    # Compare exact OMML tree including math notation and all attributes.
    return (node.tag,sorted(node.attrib.items()),node.text or "",[tree_signature(c) for c in node])
def content_signature(doc):
    # Ordered body text, table contents, OMML, images and hyperlink destinations.
    root=doc._element
    text=[(x.tag,x.text or "") for x in root.xpath(".//w:t|.//m:t")]
    tables=[[[c.text for c in r.cells] for r in t.rows] for t in doc.tables]
    math=[tree_signature(m) for m in root.xpath(".//m:oMath")]
    imgs=[]
    for b in root.xpath(".//a:blip"):
        rid=b.get(qn("r:embed"))
        imgs.append(hashlib.sha256(doc.part.related_parts[rid].blob).hexdigest())
    links=[]
    for h in root.xpath(".//w:hyperlink"):
        rid=h.get(qn("r:id"))
        links.append(doc.part.rels[rid].target_ref if rid else h.get(qn("w:anchor")))
    return {"text":text,"tables":tables,"math":math,"images":imgs,"links":links}
def sig_hash(s):
    return hashlib.sha256(json.dumps(s,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def style_document(doc, main):
    for sec in doc.sections:
        # Keep A4 and single column for anonymous review; adopt inspected margins.
        sec.left_margin=Pt(sec0["left_pt"]);sec.right_margin=Pt(sec0["right_pt"])
        sec.top_margin=Pt(sec0["top_pt"]);sec.bottom_margin=Pt(sec0["bottom_pt"])
        cols=sec._sectPr.find(qn("w:cols"))
        if cols is not None:assert int(cols.get(qn("w:num"),"1"))==1
    for name in ("Normal","Body Text","First Paragraph","Compact"):
        if name in doc.styles:
            st=doc.styles[name];st.font.name="Times New Roman";st.font.size=Pt(10.5)
            st.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
            st.paragraph_format.line_spacing=1.15
            st.paragraph_format.space_after=Pt(5)
    title=doc.styles["Title"];title.font.size=Pt(20 if main else 17)
    title.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for i in range(1,5):
        h=doc.styles[f"Heading {i}"];h.font.size=Pt(12 if i<=2 else 11)
        h.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.LEFT
        h.paragraph_format.keep_with_next=True
        h.paragraph_format.space_before=Pt(10);h.paragraph_format.space_after=Pt(5)
    math_count=0
    for i,p in enumerate(doc.paragraphs):
        t=p.text
        if p._p.xpath(".//m:oMath") and not t.strip():
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_together=True
            p.paragraph_format.space_before=Pt(4);p.paragraph_format.space_after=Pt(6)
            # Original equation and number stay together, without altering OMML.
            if i>0 and doc.paragraphs[i-1].text.strip() and not doc.paragraphs[i-1]._p.xpath(".//w:drawing"):
                doc.paragraphs[i-1].paragraph_format.keep_with_next=True
            math_count+=1
        elif t.startswith("Fig. "):
            p.alignment=WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.keep_together=True
            for r in p.runs:r.font.size=Pt(9.5)
        elif t.startswith(("Table ","Supplementary Table ")):
            p.alignment=WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.keep_with_next=True
        elif re.match(r"^\[\d+\]",t):
            p.alignment=WD_ALIGN_PARAGRAPH.LEFT
            for r in p.runs:r.font.size=Pt(9.5)
        elif t.startswith("Keywords:"):
            p.alignment=WD_ALIGN_PARAGRAPH.LEFT
        elif p.style.name in ("Normal","Body Text","First Paragraph","Compact") and t.strip():
            p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    # Retain numeric alignment and avoid inherited justification in narrow cells.
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    if p.alignment not in (WD_ALIGN_PARAGRAPH.RIGHT,WD_ALIGN_PARAGRAPH.CENTER):
                        p.alignment=WD_ALIGN_PARAGRAPH.LEFT
    # Supplemental table captions are followed by a provenance paragraph.
    # Keep both with the first table row, not on the preceding page.
    for p in doc.paragraphs:
        if p.text.startswith("Source:") and p._p.getnext() is not None and p._p.getnext().tag==qn("w:tbl"):
            p.paragraph_format.keep_with_next=True
            p.paragraph_format.keep_together=True
    if main:assert math_count==9,math_count
    return math_count
report={"formatting_edition":"v0.8.1","source_edition":manifest["edition"],"baseline_archive":"d36b3150467d6d935cfcd71da8d338b0be55fd8c","publisher_template_sha256":template["sha256"],"status":"Internal author-review candidate; no submission clearance","documents":{},"decisions":{"adopted":{"body_font":"Times New Roman","body_pt":10.5,"body_alignment":"justified","title_pt":20,"left_right_pt":51.05,"top_pt":56.7,"bottom_pt":76.55},"retained_review_deviations":{"paper":"A4","columns":1,"heading_pt":"12/11","caption_reference_pt":9.5,"body_spacing":1.15,"equation_numbering":"original native math numbering preserved, centered as a whole","inline_math":"unchanged to preserve source content","table_cell_alignment":"left for prose; preserve explicit numeric right and centered alignment","table_source_notes":"keep with first table row"},"scope":"Selected compatible typography, not exact legacy mixed-column template conformance"}}
for name in ("GEI_anonymous_manuscript.docx","GEI_supplementary_tables.docx"):
    src=out/name; ref=baseline/name
    assert digest(ref)==old["files"][name],name
    assert digest(src)==manifest["files"][name],name
    base_sig=content_signature(Document(ref))
    d=Document(src)
    assert content_signature(d)==base_sig,"Regenerated content differs from v0.7: "+name
    count=style_document(d,name.startswith("GEI_anonymous"))
    d.save(src)
    after=content_signature(Document(src))
    assert after==base_sig,"Formatting changed content: "+name
    manifest["files"][name]=digest(src)
    report["documents"][name]={"content_sha256":sig_hash(after),"baseline_content_equal":True,"editable_equations_centered":count,"sha256":digest(src)}
manifest["formatting_edition"]="v0.8.1"
manifest["formatting_baseline_commit"]=report["baseline_archive"]
(out/"build_manifest.json").write_text(json.dumps(manifest,indent=2))
(out/"GEI_V08_FORMATTING_COMPARISON.json").write_text(json.dumps(report,indent=2))
with (out/"GEI_WORD_REVIEW.md").open("a") as f:
    f.write("\n\nv0.8.1 formatting candidate: selected publisher typography and margins applied to the two research documents; single-column A4 retained. Exact ordered body text, table cells, OMML, embedded artwork and hyperlink targets match the immutable v0.7 archive. See GEI_V08_FORMATTING_COMPARISON.json. Full page inspection and author clearance remain pending.\n")
print(json.dumps(report,indent=2))
