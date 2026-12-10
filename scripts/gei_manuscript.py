#!/usr/bin/env python3
"""Assemble anonymous review draft from immutable evidence; no simulation rerun."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from PIL import Image
P=argparse.ArgumentParser()
P.add_argument("--figures",type=Path,required=True)
P.add_argument("--out",type=Path,required=True)
P.add_argument("--revisions",type=Path,required=True)
P.add_argument("--compact",action="store_true",help="Build compact v0.6, preserving full v0.5 source")
args=P.parse_args()
out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
fig=args.figures.resolve()
mf=json.loads((fig/"figure_manifest.json").read_text())
assert mf["run"]=="47480627524-1" and mf["archive_commit"]=="8a7526f548bb09a0136576e3dca831c9fef17e82"
for r in mf["outputs"]:
    f=fig/r["path"]
    if f.suffix==".png":
        assert hashlib.sha256(f.read_bytes()).hexdigest()==r["sha256"]
        assert min(Image.open(f).info["dpi"])>=599
caps={int(n):s for n,s in re.findall(r"\*\*Fig(\d+)\.\*\* (.+)",(fig/"captions.md").read_text())}
assert len(caps)==8
names={int(x.name[3:5]):x for x in fig.glob("Fig*.png")}
assert len(names)==8
revision_specs={
    6:("exp11a","47618045687-1","exp11a_corrected_benchmark","Corrected expanded and matched-thermostat perfect-foresight incumbents versus historical causal flexible dispatch. N/A denotes unavailable feasible cost, including the infeasible matched B200 75% LLM case at 350 kW. Original dynamic-capacity settings."),
    9:("exp11b","47619719920-1","exp11b_cost_ramp_tradeoff","Revised 600 kW 30%/4 h cost–ramp trade-offs among predefined feasible policies; diamond indicates validation-selected ramp policy. All values use the common 440 kW IT capacity."),
    10:("exp11c","47626671761-1","exp11c_robust_tradeoff","Paired cost and P95 import-ramp changes at 600 kW with 30%/4 h flexibility across new synthetic workload realizations, relative to matched flexible cost-only and fixed-IT cost-only references. Shared market period.")
}
revision_sources={}
for n,(exp,run,stem,caption) in revision_specs.items():
    root=args.revisions.resolve()/exp/run
    manifest=json.loads((root/"manifest.json").read_text())
    assert str(manifest["workflow_run_id"])==run.split("-")[0]
    assert manifest["frozen_archive_commit"]==mf["archive_commit"]
    f=root/(stem+".png"); rec=next(x for x in manifest["files"] if x["path"]==f.name)
    assert hashlib.sha256(f.read_bytes()).hexdigest()==rec["sha256"] and f.stat().st_size==rec["bytes"]
    assert min(Image.open(f).info["dpi"])>=599
    names[n]=f;caps[n]=caption
    revision_sources[exp]={"run":run,"source_commit":manifest["source_commit"],"figure_sha256":rec["sha256"]}
assert len(names)==len(caps)==10
from gei_factorial import build as build_factorial
names[9],names[10],factorial_manifest=build_factorial(args.revisions.resolve(),out/"factorial_artwork")
caps[9]="Complete matched four-way comparison at 600 kW: summed feasible energy-plus-wear cost and mean P95 import ramp across four alternative workloads. Dashed lines link fixed and 30%/4 h flexible operation within each policy; not a continuous Pareto frontier."
caps[10]="Selected ramp-aware flexible dispatch against three reference policies, 24 matched feasible synthetic realizations at 600 kW. Negative changes are improvements; the lower-left quadrant indicates lower cost and ramp. Shared market period."

draft=Path("docs/GEI_MANUSCRIPT_DRAFT.md").read_text()
tables=Path("docs/GEI_MANUSCRIPT_TABLES.md").read_text()
title=draft.splitlines()[0][2:]
body=draft[draft.index("## Abstract"):draft.index("## References — working DOI list")]
# Explicitly correct figure first-mention order by placing Fig. 1 before the system details.
body=body.replace("## 2. Measurement-informed system model","## 2. Measurement-informed system model\n\nThe measurement-informed system and historical causal control architecture are illustrated in Fig. 1. The revised delivery-day price assumption and ramp objective are specified in Section 3.4.")
body=body.replace("Fig. 1 shows the historical coupled structure. ","")
caps[1]+=" Historical cost-oriented architecture; revised price information, fixed capacity and ramp penalties are described in Section 3.4."
body=body.replace("tabular Q-learning and continuous-action Soft Actor-Critic (SAC).","tabular Q-learning [13] and continuous-action Soft Actor-Critic (SAC) [14].")
eqs=[
r"C\frac{dT}{dt}=P_{\mathrm{IT}}+U_A(T_a-T)-Q",
r"T_{t+1}=aT_t+(1-a)\left[T_{a,t}+\frac{P_{\mathrm{IT},t}-Q_t}{U_A}\right]",
r"P_{\mathrm{fac},t}=1.05P_{\mathrm{IT},t}+\frac{Q_t}{\mathrm{COP}_t}",
r"v_t+g_t+d_t=P_{\mathrm{fac},t}-u_t+c_t+k_t",
r"E_{t+1}=E_t+\Delta t\left(\eta_c c_t-\frac{d_t}{\eta_d}\right)",
r"J=\sum_t\frac{\Delta t}{1000}\left(\lambda_t g_t+w\frac{d_t}{\eta_d}\right)",
r"P_{\mathrm{IT},t}=(1-f)P^0_{\mathrm{IT},t}+\frac{X_t}{\Delta t}",
r"J_{\mathrm{plan}}=J+\Pi_{\mathrm{shortage}}+\alpha\sum_i R_i+\beta\sum_i P_i+\gamma\sum_i S_i+\epsilon_{\mathrm{tie}}",
r"D_i\leq\sum_{j=0}^{i}X_j\leq W+\sum_{j=0}^{i}A_j"]
for n,eq in enumerate(eqs,1):
    body,nsub=re.subn(r"(?m)^.+?    \("+str(n)+r"\)$",lambda m:"$$"+eq+r"\qquad ("+str(n)+")$$",body)
    assert nsub==1,(n,nsub)
def table(n):
    m=re.search(r"(?ms)^## Table "+str(n)+r"\. (.+?)\nSource: (.+?)\n(\|.+?)(?=\n\n|\Z)",tables)
    assert m,n
    return "\n\n**Table "+str(n)+". "+m[1]+"**\n\n"+m[3]+"\n\n"
def figure(n):
    # Standalone inline graphic with a caption paragraph, so numbering stays explicit.
    return "\n\n![]("+names[n].as_posix()+"){width=6.65in}\n\n**Fig. "+str(n)+".** "+caps[n]+"\n\n"
body=body.replace("illustrated in Fig. 1.","illustrated in Fig. 1."+figure(1))
body=body.replace("not an efficiency or throughput comparison.","not an efficiency or throughput comparison."+figure(2)+table(1))
body=body.replace("shortage alone is insufficient.","shortage alone is insufficient."+table(2)+figure(3))
body=body.replace("not selected as proof of typical or optimal performance.","not selected as proof of typical or optimal performance."+figure(4))
body=body.replace("27 of 40 pairs meet feasibility in both variants.","27 of 40 pairs meet feasibility in both variants."+table(3)+figure(5))
body=body.replace("imperfect forecasts or algorithmic quality.","imperfect forecasts or algorithmic quality."+figure(6))
body=body.replace("under the assumed joint perturbations.","under the assumed joint perturbations."+figure(7))
body=body.replace("the replay was not prospectively blinded.","the replay was not prospectively blinded."+figure(8))
body=body.replace("comparisons here are internal to the revised experiment.","comparisons here are internal to the revised experiment."+table(4)+figure(9))
body=body.replace("The results quantify conditional variability across new synthetic traces, not a probability of field success.","The results quantify conditional variability across new synthetic traces, not a probability of field success."+table(5)+figure(10))
# Publisher records checked 6 December 2026. Use available-online status instead
# of inventing final page numbers for articles in press.
refs=[
"Chen M, Zhao Y, Li Y, Peng P, Tang X. Optimal operation of Internet Data Center with PV and energy storage type of UPS clusters. Global Energy Interconnection 2024;7:61–70. https://doi.org/10.1016/j.gloei.2024.01.006",
"Yong P, Yang Z, Jiang H, Zhang N, Kang C. Scheduling IDC-based virtual power plants considering backup power. Electric Power Systems Research 2024;234:110673. https://doi.org/10.1016/j.epsr.2024.110673",
"Zhang Y, Tsiligkaridis A, Paschalidis IC, Coskun AK. Data center and load aggregator coordination towards electricity demand response. Sustainable Computing: Informatics and Systems 2024;42:100957. https://doi.org/10.1016/j.suscom.2024.100957",
"Zeng B, Xu X, Yang F. Assessing the capacity value of demand flexibility from aggregated small Internet data centers in power distribution systems. Global Energy Interconnection 2025;8:460–473. https://doi.org/10.1016/j.gloei.2024.08.013",
"Caprara A, Yu Y, Teng F, Junyent-Ferré A, Bullich-Massagué E, Aragüés-Peñalba M. Data center workload flexibility for power system demand response: Evidence from Alibaba traces. International Journal of Electrical Power & Energy Systems 2026;178:111940. https://doi.org/10.1016/j.ijepes.2026.111940",
"Yang H, Si Y, Liu Y, Mu S, Huang J, Luo Y. Capacity optimization of data center microgrid coupling computing-power and electricity consumption. Global Energy Interconnection 2026. Available online 8 July 2026. https://doi.org/10.1016/j.gloei.2026.06.003",
"Shamseldein M. Co-Located AI data centers, hydrogen production, and battery storage: a multi-timescale grid-connection assessment. Global Energy Interconnection 2026. Available online 16 September 2026. https://doi.org/10.1016/j.gloei.2026.08.002",
"Li P, Han Z, Li Y, Lan Y, Wu D, Wang Z, Han Z. Collaborative optimization of multi-data centers energy system and energy storage scheduling strategy based on load migration. Energy and Buildings 2026;118451. https://doi.org/10.1016/j.enbuild.2026.118451",
"Xie X, Huang C, Hu Q, Wu Z, Bu S, Li F. Risk-aware coordinated scheduling of battery storage and AI data centers with decoupled multi-layer AI workload models. Applied Energy, article 128836, available online 2026. https://doi.org/10.1016/j.apenergy.2026.128836",
"Elsayed AAE, Al-Obaidi AA, Farag HEZ. Characterization of high-resolution AI data center training workloads on single and multiple GPU nodes. Scientific Data 2026;13:1268. https://doi.org/10.1038/s41597-026-07496-6",
"Elsayed AAE, Al-Obaidi AA, Farag HEZ. High-resolution-AI-Data-Center-Training-Workloads-Dataset. Figshare; 2026. https://doi.org/10.6084/m9.figshare.31654879.v1",
"Bundesnetzagentur | SMARD.de. Market data downloads: Germany/Luxembourg day-ahead prices. https://www.smard.de/en/downloadcenter/download-market-data/ (accessed 5 December 2026).",
"Watkins CJCH, Dayan P. Technical note: Q-learning. Machine Learning 1992;8:279–292. https://doi.org/10.1023/A:1022676722315",
"Haarnoja T, Zhou A, Abbeel P, Levine S. Soft Actor-Critic: Off-Policy Maximum Entropy Deep Reinforcement Learning with a Stochastic Actor. Proceedings of the 35th International Conference on Machine Learning. PMLR 2018;80:1861–1870. https://proceedings.mlr.press/v80/haarnoja18b.html",
"Yang Y, Chen Y, Yuan M, Zhou H, Zhao Y, Cheng W, Feng H, Wang J, Xiao T, Lin B. Power-energy profiling of AI data center workloads reveals objective-specific grid flexibility and coordination risks. Advances in Applied Energy 2026;100322. https://doi.org/10.1016/j.adapen.2026.100322",
"Wang Y, Guo Q, Chen M. Providing load flexibility by reshaping power profiles of large language model workloads. Advances in Applied Energy 2025;19:100232. https://doi.org/10.1016/j.adapen.2025.100232"]
# pandoc interprets bracket text as links only if a definition exists. Explicit paragraph numbers preserved.
references="\n\n## References\n\n"+"\n\n".join(f"[{i}] {r}" for i,r in enumerate(refs,1))+"\n"
source="% "+title+"\n\n"+body+references
# Declarations are separate, not invented in the anonymous document.
supp="# Supplementary numerical tables\n\n"+tables[tables.index("## Supplementary Table S1"):tables.index("These working tables")]
supp=re.sub(r"(?m)^(Source: .+)$",r"\1\n",supp)
# Compact edition retains complete historical methods and results separately.
main_figs={2:"1",6:"2",9:"3",10:"4"}
main_tables={1:"1",4:"2",5:"3"}
supp_figs={1:"S1",3:"S2",4:"S3",5:"S4",7:"S5",8:"S6"}
supp_tables={2:"S1",3:"S2"}
existing_supp_tables={f"S{i}":f"S{i+2}" for i in range(1,7)}
def remap_existing_supp_tables(text):
    return re.sub(r"\bS[1-6]\b",lambda m:existing_supp_tables[m[0]],text)
if args.compact:
    full=body
    compact=Path("docs/GEI_MANUSCRIPT_COMPACT_V06.md").read_text(encoding="utf-8")
    compact=remap_existing_supp_tables(compact[compact.index("## Abstract"):])
    for n,eq in enumerate(eqs,1):
        compact,nsub=re.subn(r"(?m)^.+?    \("+str(n)+r"\)$",lambda m:"$"+eq+r"\qquad ("+str(n)+")$",compact)
        assert nsub==1,(n,nsub)
    def main_fig(m):
        n=int(m[1]);return figure(n).replace("**Fig. "+str(n)+".**","**Fig. "+main_figs[n]+".**",1)
    def main_table(m):
        n=int(m[1]);return table(n).replace("**Table "+str(n)+".","**Table "+main_tables[n]+".",1)
    compact=re.sub(r"\[\[FIG:(\d+)\]\]",main_fig,compact)
    compact=re.sub(r"\[\[TABLE:(\d+)\]\]",main_table,compact)
    assert "[[FIG:" not in compact and "[[TABLE:" not in compact
    source="% "+title+"\n\n"+compact+references
    # Preserve exact historical narrative and graphics from the expanded v0.5.
    hist_methods=full[full.index("### 3.1 Causal joint scheduling"):full.index("### 3.3 Evaluation and metrics")]
    hist_results=full[full.index("### 4.1 Economic performance and service feasibility"):full.index("### 4.6 Grid-aware coordination on the 73-day evaluation")]
    # Corrected oracle already in main; do not embed a second copy of Fig. 2.
    hist_results=hist_results.replace(figure(6),"")
    assert names[6].as_posix() not in hist_results
    def remap_fig(m):
        old=int(m[2]);label=supp_figs.get(old,main_figs.get(old))
        assert label is not None
        return m[1]+" "+label
    def remap_table(m):
        old=int(m[1]);label=supp_tables.get(old,main_tables.get(old))
        assert label is not None
        return "Table "+label
    hist_results=re.sub(r"(Fig\.|Figure) (\d+)(?!\d)",remap_fig,hist_results)
    hist_results=re.sub(r"Table (\d+)(?!\d)",remap_table,hist_results)
    hist_results=re.sub(r"(?m)^### 4\.(\d+) ",lambda m:"### S2."+m[1]+" ",hist_results)
    hist_methods=hist_methods.replace("### 3.1 ","### S1.1 ").replace("### 3.2 ","### S1.2 ").replace("section 3.1","Section S1.1")
    caps[1]=caps[1].replace("Section 3.4","Section 3.1 of the main manuscript")
    arch=figure(1).replace("**Fig. 1.**","**Fig. S1.**",1)
    supp="# Supplementary methods and results\n\nReference numbers refer to the main manuscript. Figures S1–S6 and Tables S1–S2 preserve the historical v0.5 evidence; the corrected oracle plot is Fig. 2 of the main manuscript.\n\n## S1. Historical control methods\n\n"+arch+hist_methods+"\n\n## S2. Historical results\n\n"+hist_results+"\n\n## S3. Additional numerical tables\n\n"+remap_existing_supp_tables(supp[supp.index("## Supplementary Table S1"):])
    # Historical tables appear first (S1–S2); previous S1–S6 become S3–S8.
    assert all(names[i].as_posix() in supp for i in supp_figs)
    assert all(names[i].as_posix() not in supp for i in main_figs)
    (out/"artwork_numbering.json").write_text(json.dumps({"original_main_figures":main_figs,"original_supplementary_figures":supp_figs,"original_main_tables":main_tables,"original_supplementary_tables":supp_tables,"existing_supplementary_tables":existing_supp_tables},indent=2))

def build(md,name,main=False):
    tmp=out/(name+".md");tmp.write_text(md,encoding="utf-8")
    target=out/(name+".docx")
    subprocess.run(["pandoc",str(tmp),"-f","markdown-implicit_figures-smart","-t","docx","-o",str(target)],check=True)
    doc=Document(target)
    sec=doc.sections[0];sec.page_width=Inches(8.27);sec.page_height=Inches(11.69)
    sec.left_margin=sec.right_margin=Inches(.8);sec.top_margin=sec.bottom_margin=Inches(.8)
    sec.header_distance=sec.footer_distance=Inches(.4)
    for st in doc.styles:
        if st.type==1:
            st.font.name="Times New Roman";st.font.color.rgb=RGBColor(0,0,0);st.font.size=Pt(11)
    normal=doc.styles["Normal"];normal.paragraph_format.line_spacing=1.15;normal.paragraph_format.space_after=Pt(6)
    for name2 in ["Body Text","First Paragraph","Compact"]:
        if name2 in doc.styles:
            st=doc.styles[name2];st.base_style=normal;st.paragraph_format.line_spacing=1.15;st.paragraph_format.space_after=Pt(6)
    for i in range(1,5):
        s=doc.styles[f"Heading {i}"];s.font.size=Pt(13 if i<=2 else 12);s.font.bold=True;s.paragraph_format.space_before=Pt(11);s.paragraph_format.space_after=Pt(5);s.paragraph_format.keep_with_next=True
    st=doc.styles["Title"];st.font.size=Pt(17);st.font.bold=True;st.paragraph_format.space_after=Pt(12)
    # Avoid title/subtitle metadata and personal properties.
    doc.core_properties.author="";doc.core_properties.last_modified_by="";doc.core_properties.title=title if main else "Supplementary numerical tables";doc.core_properties.comments=""
    header=sec.header.paragraphs[0];header.text="Anonymous research manuscript • review draft" if main else name.replace("GEI_","").replace("_"," ").capitalize()+" • review draft";header.runs[0].font.size=Pt(9)
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=footer.add_run();fld=OxmlElement("w:fldSimple");fld.set(qn("w:instr"),"PAGE");r._r.addnext(fld)
    for i,p in enumerate(doc.paragraphs):
        txt=p.text
        if p._p.xpath(".//w:drawing"):
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True;p.paragraph_format.space_before=Pt(8)
            # Ensure tall artwork + caption fits within page body, without resampling.
            for drawing in p._p.xpath(".//wp:inline"):
                ext=drawing.xpath("./wp:extent")[0];cx=int(ext.get("cx"));cy=int(ext.get("cy"))
                scale=min(1,Inches(6.65)/cx,Inches(7.7)/cy)
                if scale<1:
                    for e in drawing.xpath("./wp:extent|.//a:xfrm/a:ext"):
                        e.set("cx",str(int(cx*scale)));e.set("cy",str(int(cy*scale)))
                if i+1<len(doc.paragraphs):
                    drawing.xpath("./wp:docPr")[0].set("descr",doc.paragraphs[i+1].text)
        if txt.startswith("Fig. "):
            p.paragraph_format.keep_together=True;p.paragraph_format.space_after=Pt(10)
            for rr in p.runs:rr.font.size=Pt(10)
        if txt.startswith("Table ") or txt.startswith("Supplementary Table "):
            p.paragraph_format.keep_with_next=True;p.paragraph_format.keep_together=True
        if re.match(r"^\[\d+\]",txt):
            p.paragraph_format.left_indent=Inches(.28);p.paragraph_format.first_line_indent=Inches(-.28);p.paragraph_format.keep_together=True;p.paragraph_format.space_after=Pt(2);p.paragraph_format.line_spacing=1.0
            for rr in p.runs:rr.font.size=Pt(10)
    for t in doc.tables:
        t.alignment=WD_TABLE_ALIGNMENT.CENTER
        for i,row in enumerate(t.rows):
            trpr=row._tr.get_or_add_trPr();cant=OxmlElement("w:cantSplit");trpr.append(cant)
            if i==0:trpr.append(OxmlElement("w:tblHeader"))
            for cell in row.cells:
                cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for p in cell.paragraphs:
                    p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(3);p.paragraph_format.line_spacing=1.0
                    for rr in p.runs:rr.font.size=Pt(9);rr.bold=(i==0)
    doc.save(target);tmp.unlink()
    return target
a=build(source,"GEI_anonymous_manuscript",True)
b=build(supp,"GEI_supplementary_tables")
for name in ("GEI_cover_letter","GEI_highlights","GEI_title_page","GEI_author_declarations","GEI_rights_requests"):
    build(Path("docs/gei_submission",name+".md").read_text(encoding="utf-8"),name)
import zipfile
from lxml import etree
with zipfile.ZipFile(a) as z:
    x=etree.fromstring(z.read("word/document.xml"));ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main","m":"http://schemas.openxmlformats.org/officeDocument/2006/math","wp":"http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"}
    checks={"figures":len(x.xpath("//wp:inline",namespaces=ns)),"tables":len(x.xpath("//w:tbl",namespaces=ns)),"editable_equations":len(x.xpath("//m:oMath",namespaces=ns))}
expected={"figures":4,"tables":3,"editable_equations":9} if args.compact else {"figures":10,"tables":5,"editable_equations":9}
assert checks==expected,checks
sd=Document(b)
assert len(sd.tables)==(8 if args.compact else 6)
assert len(sd.inline_shapes)==(6 if args.compact else 0)
checks["supplementary_tables"]=len(sd.tables)
checks["supplementary_figures"]=len(sd.inline_shapes)
def words(text):
    return len(re.findall(r"\b\w+(?:[’\-]\w+)*\b",text))
mdoc=Document(a);paragraphs=[p.text for p in mdoc.paragraphs];ix=paragraphs.index("References")
checks["approx_body_words"]=words("\n".join(paragraphs[:ix]))
checks["approx_reference_words"]=words("\n".join(paragraphs[ix:]))
checks["approx_table_words"]=sum(words(c.text) for t in mdoc.tables for row in t.rows for c in row.cells)
checks["approx_total_words"]=sum(checks[k] for k in ("approx_body_words","approx_reference_words","approx_table_words"))
if args.compact:
    assert checks["approx_total_words"]<=5000,checks

review=("# Word assembly review — author draft\n\n"
"Frozen run 47480627524-1; artwork commit 206606c5dd32f8a5a47078aee990ae93c19bcdaf. "
"Original and revision PNG hashes verified; factorial and robustness plots regenerated from hash-verified EXP11b/c summaries. No simulations changed. "+
("Compact edition: four main figures, six supplementary figures, three main tables and eight supplementary tables; artwork_numbering.json maps immutable source artwork. " if args.compact else "")+
"Single-column A4 native Word layout, editable OMML equations and tables. "
"Official legacy Word template was not applied; final template conformity, page-level visual review and author approval required. "
"Targeted full-text and excerpt appraisal updated 8 December 2026; see GEI_LITERATURE_APPRAISAL_V05.md. Some closest publisher full texts and final issue metadata remain pending. "
"GPU CSV byte identity verified against Figshare version 1; conflicting licensing notices and SMARD permissions remain unresolved. Draft not cleared for external distribution or submission. "
"Cover letter, highlights, title-page template, author declarations and unsent rights requests generated separately. CRediT, funding, conflicts, data availability and AI disclosure require author verification. "
"Keep identity-bearing repository links outside anonymized review copy.\n\n"
"Structural checks: "+json.dumps(checks)+"\n")
(out/"GEI_WORD_REVIEW.md").write_text(review)
(out/"build_manifest.json").write_text(json.dumps({"edition":"v0.7 compact" if args.compact else "v0.5 full","run":mf["run"],"archive_commit":mf["archive_commit"],"figure_commit":"206606c5dd32f8a5a47078aee990ae93c19bcdaf","revision_sources":revision_sources,"factorial_manifest":factorial_manifest,"checks":checks,"files":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob("*.docx")}},indent=2))
print(checks)
