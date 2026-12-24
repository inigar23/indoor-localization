"""
Build the Complete Single-Column Research Paper (Defence Science Journal Structural Style):
- Single-column layout throughout (as explicitly requested by advisor).
- Structural conventions modeled on Anusha, Ramanathan & Jayakumar (Amrita, DSJ 2019):
  Title -> Authors/Affiliation -> Abstract -> Keywords ->
  1. Introduction -> 2. Literature Survey (incl. Taxonomy Tree + DE/PSO/Hybrid DE-PSO review) ->
  3. Methodology (incl. Related Works under Methodology + 3 Novelties) ->
  4. Simulation Setup (live UI + 3D rooms + dual-log GitHub datasets ABOVE Results) ->
  5. Results and Discussions (EVERY table includes Need, Column Definitions, 3-line Table,
     Table Conclusion, Benchmark Comparison, and Problem Statement Alignment) ->
  6. Conclusion (elaborated) -> References (19 verified citations) -> Contributors.

Reads 100% real, verified outputs from:
  - data/novelty_experiments.json
  - data/experiments_cache.pkl
"""

import json
import pickle
import shutil
from pathlib import Path
from typing import List

import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from word_math import add_omml_equation_block, append_rich_text

REPO_ROOT = Path(r"C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization")
NOV_PATH = REPO_ROOT / "data" / "novelty_experiments.json"
CACHE_PATH = REPO_ROOT / "data" / "experiments_cache.pkl"
FIG_DIR = REPO_ROOT / "Research_Figures"

OUT_DOCX = REPO_ROOT / "Indoor_Localization_SingleColumn_Paper.docx"
OUT_MD = REPO_ROOT / "Indoor_Localization_SingleColumn_Paper.md"
DESKTOP_DOCX = Path(r"C:\Users\Ragini V S\OneDrive\Desktop\Indoor_Localization_SingleColumn_Paper.docx")
DOWNLOADS_DOCX = Path(r"C:\Users\Ragini V S\Downloads\Indoor_Localization_SingleColumn_Paper.docx")


def set_cell_bg(cell, hex_color: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=55, bottom=55, left=75, right=75):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for name, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_academic_table_borders(table):
    """Classic 3-line academic borders (matching Defence Science Journal style)."""
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="10" w:space="0" w:color="000000"/>'
        f'  <w:bottom w:val="single" w:sz="10" w:space="0" w:color="000000"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'  <w:insideV w:val="none"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_page_number_field(paragraph):
    run = paragraph.add_run()
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    fldChar1 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instrText = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>')
    fldChar2 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    fldChar3 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run._r.extend([fldChar1, instrText, fldChar2, fldChar3])


def build_paper():
    with open(NOV_PATH, "r", encoding="utf-8") as f:
        nov = json.load(f)
    with open(CACHE_PATH, "rb") as f:
        cache = pickle.load(f)

    doc = docx.Document()
    md: List[str] = []

    # Single-column page setup with comfortable academic margins
    for sec in doc.sections:
        sec.top_margin = Inches(0.72)
        sec.bottom_margin = Inches(0.72)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)
        sec.different_first_page_header_footer = True

        hdr = sec.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hr = hdr.add_run("Ragini V S: Ceiling-Aware Hybrid DE-PSO Anchor Placement for 3D UWB Indoor Localization")
        hr.font.name = "Times New Roman"
        hr.font.size = Pt(8)
        hr.font.italic = True
        hr.font.color.rgb = RGBColor(80, 80, 80)

        ftr = sec.footer.paragraphs[0]
        ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_page_number_field(ftr)

    # First-page journal-style banner
    BLACK = RGBColor(0, 0, 0)
    MUTED = RGBColor(65, 65, 65)

    p_top = doc.add_paragraph()
    p_top.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_top.paragraph_format.space_after = Pt(6)
    rt = p_top.add_run(
        "Research Manuscript — Single-Column Format  |  "
        "Department of Computer and Communication Engineering, Amrita School of Engineering"
    )
    rt.font.name = "Times New Roman"
    rt.font.size = Pt(8.5)
    rt.font.italic = True
    rt.font.color.rgb = MUTED

    # Subtle horizontal rule under banner
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="3" w:color="000000"/></w:pBdr>')
    p_top._p.get_or_add_pPr().append(pBdr)

    def add_title(text: str):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(5)
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(16)
        r.font.bold = True
        r.font.color.rgb = BLACK
        md.append(f"# {text}\n")

    def add_authors(names: str, affil: str, email: str):
        p1 = doc.add_paragraph()
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.paragraph_format.space_after = Pt(2)
        r1 = p1.add_run(names)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(11)
        r1.font.color.rgb = BLACK

        p2 = doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_after = Pt(1)
        r2 = p2.add_run(affil)
        r2.font.name = "Times New Roman"
        r2.font.size = Pt(9.5)
        r2.font.italic = True
        r2.font.color.rgb = BLACK

        p3 = doc.add_paragraph()
        p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p3.paragraph_format.space_after = Pt(8)
        r3 = p3.add_run(email)
        r3.font.name = "Times New Roman"
        r3.font.size = Pt(9)
        r3.font.italic = True
        r3.font.color.rgb = BLACK
        md.append(f"**{names}**  \n*{affil}*  \n`{email}`\n")

    def add_h1(text: str):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(11.5)
        r.font.bold = True
        r.font.color.rgb = BLACK
        md.append(f"\n---\n\n## {text}\n")

    def add_h2(text: str):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.font.bold = True
        r.font.italic = True
        r.font.color.rgb = BLACK
        md.append(f"\n### {text}\n")

    def add_para(text: str, bold_prefix: str = "", italic: bool = False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=9.8):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4.5)
        p.paragraph_format.line_spacing = 1.15
        if bold_prefix:
            append_rich_text(p, bold_prefix, font_size=size, base_bold=True, base_italic=False, color=BLACK)
        append_rich_text(p, text, font_size=size, base_bold=False, base_italic=italic, color=BLACK)
        if bold_prefix:
            md.append(f"**{bold_prefix.strip()}** {text}\n")
        else:
            md.append(f"{text}\n")

    def add_bullet(bold_prefix: str, text: str):
        p = doc.add_paragraph(style="List Bullet")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2.5)
        p.paragraph_format.line_spacing = 1.12
        if bold_prefix:
            append_rich_text(p, bold_prefix, font_size=9.4, base_bold=True, base_italic=False, color=BLACK)
        append_rich_text(p, text, font_size=9.4, base_bold=False, base_italic=False, color=BLACK)
        if bold_prefix:
            md.append(f"- **{bold_prefix.strip()}** {text}")
        else:
            md.append(f"- {text}")

    def add_equation(eq_key: str, md_fallback: str = ""):
        add_omml_equation_block(doc, eq_key, width_in=6.85)
        md.append(f"\n`{md_fallback or eq_key}`\n")

    def add_code_block(text: str):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.right_indent = Inches(0.25)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(5)
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="F8FAFC"/>')
        bdr = parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/>'
            f'<w:bottom w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/>'
            f'<w:left w:val="single" w:sz="12" w:space="6" w:color="1E293B"/>'
            f'</w:pBdr>'
        )
        p._p.get_or_add_pPr().extend([shd, bdr])
        r = p.add_run(text)
        r.font.name = "Consolas"
        r.font.size = Pt(7.9)
        r.font.color.rgb = BLACK
        md.append(f"\n```text\n{text}\n```\n")

    def add_figure(filename: str, caption: str, width_in: float = 6.3, framed: bool = False):
        img_path = FIG_DIR / filename
        if not img_path.exists():
            return
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        if framed:
            # Clean white-box academic border around screenshot figures (matches white journal paper)
            bdr = parse_xml(
                f'<w:pBdr {nsdecls("w")}>'
                f'  <w:top w:val="single" w:sz="8" w:space="6" w:color="1E293B"/>'
                f'  <w:left w:val="single" w:sz="8" w:space="6" w:color="1E293B"/>'
                f'  <w:bottom w:val="single" w:sz="8" w:space="6" w:color="1E293B"/>'
                f'  <w:right w:val="single" w:sz="8" w:space="6" w:color="1E293B"/>'
                f'</w:pBdr>'
            )
            shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="FFFFFF"/>')
            p._p.get_or_add_pPr().extend([bdr, shd])
        p.add_run().add_picture(str(img_path), width=Inches(width_in))

        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_after = Pt(6)
        append_rich_text(cp, caption, font_size=8.8, base_bold=False, color=BLACK)
        md.append(f"\n![{caption}](Research_Figures/{filename})\n*{caption}*\n")

    def add_table_full(
        caption: str,
        need: str,
        col_defs: List[str],
        headers: List[str],
        rows: List[List[str]],
        conclusion: str,
        benchmark: str = "",
        ps_alignment: str = "",
        font_size: float = 7.7,
    ):
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(9)
        cp.paragraph_format.space_after = Pt(2.5)
        cp.paragraph_format.keep_with_next = True
        cr = cp.add_run(caption)
        cr.font.name = "Times New Roman"
        cr.font.size = Pt(9.5)
        cr.font.bold = True
        cr.font.color.rgb = BLACK
        md.append(f"\n#### {caption}\n")

        if need:
            add_para(need, bold_prefix="Need & Purpose of This Table: ", size=9.1)

        if col_defs:
            add_para("Column definitions:", bold_prefix="Column Definitions — ", size=9.0)
            for cd in col_defs:
                if ":" in cd:
                    k, v = cd.split(":", 1)
                    add_bullet(k + ":", v)
                else:
                    add_bullet("", cd)
            md.append("")

        table = doc.add_table(rows=1 + len(rows), cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True
        set_academic_table_borders(table)

        for i, h in enumerate(headers):
            c = table.rows[0].cells[i]
            c.text = ""
            set_cell_bg(c, "F1F5F9")
            set_cell_margins(c, top=55, bottom=55, left=55, right=55)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            append_rich_text(p, h, font_size=font_size, base_bold=True, color=BLACK)

        for r_idx, row in enumerate(rows):
            for c_idx, val in enumerate(row):
                c = table.rows[r_idx + 1].cells[c_idx]
                c.text = ""
                if r_idx % 2 == 1:
                    set_cell_bg(c, "FAFAFA")
                set_cell_margins(c, top=42, bottom=42, left=52, right=52)
                p = c.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx == 0 else WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                append_rich_text(p, str(val), font_size=font_size - 0.1, base_bold=False, color=BLACK)

        md.append("| " + " | ".join(headers) + " |")
        md.append("| " + " | ".join([":---"] + [":---:"] * (len(headers) - 1)) + " |")
        for row in rows:
            md.append("| " + " | ".join(str(v) for v in row) + " |")
        md.append("")

        p_sp = doc.add_paragraph()
        p_sp.paragraph_format.space_before = Pt(2)
        p_sp.paragraph_format.space_after = Pt(0)

        if conclusion:
            add_para(conclusion, bold_prefix="Table Conclusion: ", size=9.1)
        if benchmark:
            add_para(benchmark, bold_prefix="Benchmark Comparison: ", size=9.1)
        if ps_alignment:
            add_para(ps_alignment, bold_prefix="Problem Statement Alignment (What We Achieve): ", size=9.1)

    # Pull key real metrics for Abstract / Intro / Results / Conclusion
    pv = nov["public_validation"]
    lc = pv["complex_out"]
    ll = pv["long_out"]
    t_cl = pv["cross_trajectory_corrector"]["train_complex_test_long"]
    t_lc = pv["cross_trajectory_corrector"]["train_long_test_complex"]
    rb_a = nov["room_benchmarks_nlos"]["room_a"]
    rb_b = nov["room_benchmarks_nlos"]["room_b"]
    rb_c = nov["room_benchmarks_nlos"]["room_c"]
    cr_a = nov["corrector_room_a_nlos"]

    # =========================================================================
    # TITLE, AUTHORS, ABSTRACT, KEYWORDS (DSJ STYLE, SINGLE COLUMN)
    # =========================================================================
    add_title(
        "Ceiling-Aware Hybrid DE-PSO Anchor Placement and Physics-Guided Vertical Bias "
        "Correction for 3D Ultra-Wideband Indoor Localization"
    )
    add_authors(
        "Ragini V S*",
        "Amrita School of Engineering, Amrita Vishwa Vidyapeetham, Coimbatore – 641 112, India",
        "*E-mail: cb.en.u4cce25133@cb.students.amrita.edu  |  Code: https://github.com/inigar23/indoor-localization",
    )

    p_abs_h = doc.add_paragraph()
    p_abs_h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_abs_h.paragraph_format.space_before = Pt(4)
    p_abs_h.paragraph_format.space_after = Pt(3)
    ra = p_abs_h.add_run("ABSTRACT")
    ra.font.name = "Times New Roman"
    ra.font.size = Pt(10.5)
    ra.font.bold = True
    ra.font.color.rgb = BLACK
    md.append("\n## ABSTRACT\n")

    add_para(
        "Accurate three-dimensional (3D) Ultra-Wideband (UWB) indoor localization breaks down in standard commercial "
        "and residential buildings because horizontal room spans (10–17 m) greatly exceed ceiling height (fixed at "
        "9 ft = 2.7432 m). When installers mount all anchors coplanar on the ceiling, Vertical Dilution of Precision "
        "(VDOP) explodes—a geometric failure termed the Coplanar Ceiling Trap—while concrete pillars and metal racks "
        "introduce positive Non-Line-of-Sight (NLOS) ranging biases. Existing optimization studies rarely unify "
        "low-ceiling VDOP control, obstacle NLOS clearance, and wall-mounting installability, and frequently omit "
        "validation on public hardware logs. This paper introduces three integrated, software-implemented novelties "
        "requiring zero extra tag hardware: (1) an Adaptive Hybrid Differential Evolution–Particle Swarm Optimizer "
        "(A-DEPSO) with stagnation-triggered operator switching that fuses DE global exploration with PSO local "
        "exploitation under strictly equal function-evaluation budgets (NFE = 720); (2) a Ceiling-Aware, Obstacle-NLOS, "
        "and Mounting-Feasible multi-objective fitness function (COF-GDOP) coupled with a quantitative vertical-stagger "
        "threshold sweep (Δz ≥ 1.0 m); and (3) a Physics-Guided RBF-Ridge residual bias corrector trained exclusively "
        "on Stage-1 Nonlinear Least Squares (NLS) telemetry. Validated against 3,442 public Decawave MDEK1001 frames "
        "from two GitHub logs (AUVSL/UWB-Localization), our estimator matches real horizontal RMSE (0.182–0.203 m vs. "
        "0.211–0.213 m simulated) while reproducing coplanar VDOP collapse (VDOP = 52.35–111.40). Across three obstructed "
        "low-ceiling testbeds (Rooms A, B, and C; 5 random seeds), A-DEPSO+COF-GDOP consistently outperforms staggered "
        "corners by 14.0–21.9% (Wilcoxon p ≤ 0.0014), standalone DE by 3.6–11.9%, and standalone PSO by 9.3–19.5%, "
        "cutting NLOS blockage from 45.8–58.5% down to 34.5–46.2% while keeping anchors wall-mountable. Finally, "
        "the Stage-2 Physics-Guided corrector reduces obstructed Room A 3D RMSE by 53.8–57.0% (0.692 m to 0.298 m, "
        "p < 0.0001) without adding barometers or IMUs.",
        size=9.4,
    )
    add_para(
        "Ultra-wideband (UWB); 3D indoor localization; Hybrid DE-PSO; Vertical dilution of precision (VDOP); "
        "Non-line-of-sight (NLOS); Anchor placement optimization; Physics-guided residual correction; Public benchmark validation.",
        bold_prefix="Keywords: ",
        size=9.1,
    )

    # =========================================================================
    # 1. INTRODUCTION
    # =========================================================================
    add_h1("1. INTRODUCTION")

    add_h2("1.1 Background and Motivation")
    add_para(
        "Reliable indoor localization is critical for autonomous mobile robots, smart warehouse logistics, healthcare "
        "monitoring, and emergency response where Global Navigation Satellite Systems (GNSS) are unavailable [1], [19]. "
        "Among active radio-frequency technologies, Ultra-Wideband (UWB, IEEE 802.15.4a/z) Two-Way Ranging (TWR) offers "
        "centimeter-to-decimeter Time-of-Flight (ToF) ranging accuracy (5–19 cm) and superior multipath resolution "
        "compared to narrowband Wi-Fi or Bluetooth RSSI systems [1], [2], [5]. However, deploying a UWB network that "
        "achieves reliable three-dimensional (3D) accuracy inside real buildings remains far harder than achieving "
        "2D planar tracking [4]."
    )
    add_para(
        "Standard commercial offices, laboratories, and warehouses feature wide horizontal footprints (10–17 m) beneath "
        "constrained ceilings (typically 9 ft = 2.7432 m). For cabling convenience, installers frequently mount every "
        "UWB anchor on the ceiling plane at near-uniform height. Geometrically, this compresses the vertical baseline "
        "to nearly zero, inflating Vertical Dilution of Precision (VDOP) and causing vertical (Z-axis) positioning error "
        "to explode even when horizontal (X–Y) error remains small [4], [11]. In parallel, real rooms contain concrete "
        "pillars, steel shelving racks, and partitions that obstruct line-of-sight (LOS) propagation, injecting positive "
        "Non-Line-of-Sight (NLOS) range biases of 0.3–0.6 m [2], [13]. Meanwhile, theoretical optimization studies often "
        "assume empty LOS spaces, omit statistical hypothesis testing, or place anchors at mid-air coordinates that "
        "cannot physically be mounted or cabled [16]."
    )

    add_h2("1.2 Formal Problem Statement")
    add_para(
        "To ensure that every experiment, table, and figure directly answers an explicit research requirement, we "
        "decompose the overarching problem into four measurable sub-problems (PS-1 through PS-4):"
    )
    add_bullet("PS-1 (Low-Ceiling Vertical Collapse):", "In standard rooms with fixed ceiling height H = 2.7432 m (9 ft), uniform ceiling-mounted anchors produce severe VDOP divergence and Z-axis error inflation, while the minimum vertical anchor stagger Δz required to eliminate this singularity without extra tag hardware (e.g., barometers) is unquantified.")
    add_bullet("PS-2 (Metaheuristic Premature Convergence vs. Budget):", "The 3N-dimensional anchor placement landscape is non-convex, symmetric, and multimodal. Standalone Particle Swarm Optimization (PSO) converges rapidly but traps prematurely in suboptimal basins, whereas standalone Differential Evolution (DE) preserves diversity but expends excessive evaluations under fixed compute budgets.")
    add_bullet("PS-3 (NLOS Shadowing & Un-cableable Coordinates):", "In open LOS rooms, pure geometric optimization is statistically indistinguishable from manual corner placement (Wilcoxon p = 0.1221). Yet in obstructed rooms with pillars and metal racks, corners suffer severe NLOS blockage (45–59%). Existing optimizers rarely balance GDOP, VDOP, P95 worst-case tail, NLOS ray clearance, and wall-mounting feasibility simultaneously.")
    add_bullet("PS-4 (Residual Error Mitigation & External Validity):", "Even optimized anchor placements retain systematic Z-axis/3D biases caused by residual NLOS excess delay and low-ceiling geometry. Furthermore, custom web-based localization simulators lack legitimacy unless validated against publicly available hardware/ROS UWB datasets from independent GitHub repositories.")

    add_h2("1.3 Three Core Novelties and Research Contributions")
    add_para(
        "Unlike our earlier baseline analysis, this work implements, benchmarks, and statistically verifies three "
        "distinct algorithmic and methodological novelties inside a reproducible Python + Three.js WebGL laboratory [10]:"
    )
    add_bullet("Novelty 1 — Adaptive Hybrid DE-PSO (A-DEPSO) with Stagnation-Triggered Operator Switching:", "We design and implement a true single-population hybrid optimizer that combines PSO velocity-driven local exploitation (linearly decaying inertia w: 0.90 → 0.40) with DE/current-to-best/1/bin vector-difference mutation acting on personal-best memory. When global-best improvement stalls for ≥4 iterations, mutation probability surges dynamically and perturbs the worst 20% of particles. Every generation executes exactly pop_size function evaluations, guaranteeing strictly fair equal-NFE comparisons against standalone DE and PSO.")
    add_bullet("Novelty 2 — Ceiling-Aware, Obstacle-NLOS & Mounting-Feasible Multi-Objective Fitness (COF-GDOP) + Vertical Stagger Bound:", "We replace single-term GDOP optimization with a unified 5-term fitness function integrating mean GDOP, weighted VDOP, worst-case P95 GDOP, vectorized slab-method 3D Ray-AABB NLOS blockage ratios, and a perimeter wall-mounting feasibility penalty (preventing un-cableable floating anchors). Alongside this, we derive the empirical vertical stagger curve (Δz ∈ [0.00, 2.24] m) specifying the exact minimum stagger (Δz ≥ 1.0 m) required to break the Coplanar Ceiling Trap without adding barometers.")
    add_bullet("Novelty 3 — Physics-Guided Residual Bias Corrector (Zero Extra Hardware) + Dual-Log Public Dataset Validation:", "We implement a leak-free, pure-NumPy two-stage hybrid estimator coupling Stage-1 LLS+TRF NLLS with a Stage-2 RBF-enhanced Ridge corrector trained exclusively on physical telemetry (estimated coordinates, GDOP, HDOP, VDOP, range stats, residual RMS, NLOS count) to suppress Z-axis and 3D bias without adding barometers or IMUs. We further verify our entire pipeline across 3,442 frames spanning both trajectories (complex_out.csv and long_out.csv) of the public AUVSL/UWB-Localization GitHub benchmark [3].")

    # Table 1: Problem Statement to Contribution Mapping
    add_table_full(
        caption="Table 1. Mapping Between Problem Statement Clauses, Proposed Novelties, and Verification Metrics",
        need="Establishes an explicit contract connecting every part of the Problem Statement (PS-1 to PS-4) to a concrete novelty and measurable verification metric, ensuring every subsequent table proves tangible progress.",
        col_defs=[
            "Clause: Identifier for each sub-problem defined in Section 1.2.",
            "Core Challenge: Concise statement of the real-world failure mode.",
            "Proposed Solution / Novelty: Specific implemented mechanism addressing the clause.",
            "Success Metric: Quantitative benchmark metric reported in Section 5.",
            "Evidence Location: Exact section and table verifying completion.",
        ],
        headers=["Clause", "Core Challenge", "Proposed Solution / Novelty", "Success Metric", "Evidence"],
        rows=[
            ["PS-1", "Coplanar Ceiling Trap (Z error & VDOP spike)", "Vertical stagger sweep Δz + VDOP term in COF-GDOP [N2]", "VDOP drop & Z-RMSE reduction vs. coplanar", "Sec. 5.4 (Table 11, Fig. 8)"],
            ["PS-2", "PSO premature trapping vs. DE slow convergence", "Adaptive Hybrid A-DEPSO (equal NFE = 720) [N1]", "Mean obj., convergence speed, std dev (5 seeds)", "Sec. 5.3 (Table 9, Fig. 6)"],
            ["PS-3", "NLOS pillar blockage & floating anchors", "Ray-AABB NLOS + Wall-mount penalty in COF-GDOP [N2]", "NLOS %, Mount pen. (m), 3D RMSE, Wilcoxon p", "Sec. 5.3 (Tables 9–10, Fig. 7)"],
            ["PS-4", "Residual Z bias & simulator legitimacy", "Physics-Guided Corrector [N3] + 3,442 public frames", "Before/after RMSE, cross-log transfer, XY match", "Sec. 5.1 & 5.6 (Tables 6, 14)"],
        ],
        conclusion="Every sub-problem in the Problem Statement maps 1-to-1 to an implemented, quantitatively testable software contribution evaluated in Section 5.",
        ps_alignment="Creates full traceability from motivation (Section 1) to final achievements (Table 15).",
    )

    # =========================================================================
    # 2. LITERATURE SURVEY
    # =========================================================================
    add_h1("2. LITERATURE SURVEY")

    add_h2("2.1 Classical 3D UWB Localization and the Coplanar Ceiling Problem")
    add_para(
        "Foundational indoor localization surveys by Zafari et al. [1] and Anusha et al. [19] establish clear taxonomies "
        "distinguishing device-based ranging (UWB, Wi-Fi, BLE, ultrasonic) from device-free sensing. Focusing on "
        "Decawave DW1000/DWM1000 UWB hardware, Delamare et al. [5] experimentally benchmarked static and dynamic 2D/3D "
        "industrial tracking against motion-capture ground truth, demonstrating decimeter horizontal accuracy (0.10–0.20 m) "
        "but heightened vertical sensitivity. Grasso et al. [6] evaluated UWB-TDoA self-calibration and positioning "
        "error bounds across multi-anchor cells. Critically, Zhou et al. [4] studied coplanar UWB base-station "
        "configurations where ceiling-height constraints cause poor vertical convergence, yielding 3D RMSE of 0.40–0.60 m "
        "when elevation spread is restricted. To standardize benchmarking, Bregar [2] published an open nine-node "
        "DW1000 dataset across four indoor environments on Zenodo/Scientific Data, confirming typical raw LOS/mixed "
        "ranging noise floors of σ = 0.05–0.19 m. Similarly, the open-source AUVSL Jackal UWB repository [3] supplies "
        "Decawave MDEK1001 ranging logs alongside ground-truth odometry for offline validation."
    )

    add_h2("2.2 Sensor Fusion and Machine Learning for Vertical and NLOS Mitigation")
    add_para(
        "Recent 2023–2024 efforts attempt to mitigate flat-ceiling Z-axis degradation by adding secondary sensors. "
        "Si et al. [11] tightly coupled UWB ranging with a barometer using constrained iterative least squares to "
        "counter coplanarity and pressure drift. Bao et al. [12] fused UWB with dual barometric pressure sensors "
        "(BMP) inside an optimized Kalman filter, achieving ±0.05 m vertical precision. Although effective, dual-barometer "
        "fusion increases tag cost, power consumption, calibration burden, and drift under HVAC pressure shifts. "
        "Separately, for NLOS mitigation, gradient-boosted decision trees such as XGBoost [9] have demonstrated strong "
        "tabular accuracy: Majeed et al. [13] achieved high multi-class NLOS channel identification accuracy on DW1000 "
        "waveform features, outperforming SVM and MLP baselines. However, classification alone does not fix poor "
        "physical anchor geometry before deployment."
    )

    add_h2("2.3 Metaheuristic Optimization: Why Combine DE and PSO? (Literature Rationale)")
    add_para(
        "Because 3D anchor placement optimization is NP-hard, non-convex, and permutation-symmetric, gradient-based "
        "solvers frequently stall in collinear or coplanar local minima. Two population-based metaheuristics dominate "
        "the localization optimization literature: Differential Evolution (DE), introduced by Storn and Price [7], and "
        "Particle Swarm Optimization (PSO), introduced by Kennedy and Eberhart [14]."
    )
    add_para(
        "Standalone DE for UWB anchor placement was rigorously demonstrated by Pan et al. [16] in Expert Systems with "
        "Applications (2022), minimizing CRLB/ranging-error objectives for indoor scenarios; however, pure DE mutates "
        "independently via vector differences without velocity momentum, requiring high function-evaluation budgets to "
        "fine-tune 24D coordinates (N = 8 anchors). Conversely, Wang et al. [18] (MDPI Sensors, 2025) applied a Lévy "
        "Flight-improved PSO to optimize NLOS-aware UWB base-station deployment, noting that standard PSO rapidly "
        "exploits promising regions via cognitive-social velocity updates (pbest/gbest) but suffers premature "
        "convergence and loss of population diversity in highly multimodal obstacle-laden spaces."
    )
    add_para(
        "To resolve this exact exploration–exploitation trade-off, prior foundational and localization researchers "
        "developed hybrid DE-PSO combinations: Zhang and Xie [15] first introduced DEPSO (IEEE SMC, 2003), embedding "
        "DE mutation operators into PSO to revive stagnated particles. Pant et al. [17] (IEEE ICDIM, 2008) formalized "
        "composite DE-PSO operators demonstrating superior global convergence over both standalone algorithms across "
        "continuous benchmark suites. Applied directly to wireless sensor network (WSN) localization, Zhang et al. [20] "
        "(PSODE, 2015) hybridized PSO and DE to minimize DV-Hop coordinate estimation errors, while Sujatha and "
        "Siddappa [21] (2017) combined dynamic-weight PSO with DE to improve WSN node localization stability against "
        "ranging noise. Similarly, Han et al. [22] (MDPI Sensors, 2020) fused DE mutation with PSO-style social learning "
        "for sensor-node localization. Critically, however, Table 3 reveals that these existing DE-PSO localization "
        "papers optimize 2D unknown tag coordinates in synthetic WSN/DV-Hop graphs—none of them apply adaptive "
        "stagnation-triggered DE-PSO to 3D low-ceiling UWB anchor placement with simultaneous VDOP control, Ray-AABB "
        "NLOS obstruction clearance, wall-mounting feasibility, Wilcoxon hypothesis testing, and public dataset proof."
    )

    add_figure(
        "fig_taxonomy_tree.png",
        "Fig. 1. Taxonomy tree classifying 3D UWB indoor localization and anchor placement techniques (modeled after [19]). "
        "Dark shaded leaves highlight the three novelties implemented in this paper.",
        width_in=6.6,
    )

    add_table_full(
        caption="Table 2. Comprehensive Literature Survey Comparison Matrix (2003–2025)",
        need="Synthesizes representative prior studies across all four taxonomy branches to expose exact methodological gaps addressed by our framework.",
        col_defs=[
            "Study (Year): Author, publication year, and reference number.",
            "Category & Method: Core positioning or optimization algorithm employed.",
            "Ceiling / Z-Axis / NLOS: Whether low-ceiling VDOP and/or obstacle NLOS are modeled.",
            "Extra Tag HW: Indicates whether additional non-UWB hardware (e.g., barometer) is required.",
            "Stats & Public Data: Whether Wilcoxon testing and public UWB datasets are used.",
            "Limitation Addressed: Specific gap solved by our proposed framework.",
        ],
        headers=["Study (Year)", "Category & Method", "Ceiling / Z / NLOS", "Extra HW?", "Stats / Public Data", "Gap Addressed by This Work"],
        rows=[
            ["Anusha et al. (2019) [19]", "DFL Taxonomy Survey", "2D RSSI / RF focus", "No", "Qualitative survey", "No 3D UWB geometry or anchor optimization"],
            ["Zafari et al. (2019) [1]", "Broad Localization Survey", "General indoor review", "Varies", "Survey benchmarks", "No executable optimizer or VDOP proof"],
            ["Delamare et al. (2020) [5]", "DW1000 2D/3D TWR", "Uniform static/dynamic", "No", "MoCap GT; no Wilcoxon", "No topology optimization or NLOS search"],
            ["Pan et al. (2022) [16]", "UWB Anchor Placement (DE)", "Indoor scenario-based", "No", "No AUVSL dual-log", "Standalone DE only; no PSO hybrid / Z-corr."],
            ["Zhou et al. (2022) [4]", "Coplanar UWB 3D ILS", "Coplanar ceiling focus", "No", "Custom mine/lab testbed", "No DE-PSO, no mount penalty, no ML Z-corr."],
            ["Grasso et al. (2022) [6]", "UWB-TDoA Calibration", "Multi-anchor TDoA", "No", "Custom TDoA arena", "No paired Wilcoxon or NLOS layout search"],
            ["Bregar (2023) [2]", "DW1000 Dataset (9 nodes)", "4 real indoor settings", "No", "Open Zenodo dataset", "Dataset only; no placement optimizer"],
            ["Si et al. (2023) [11]", "UWB + Barometer ILS", "Baro stabilizes Z-axis", "Yes (Baro)", "Custom altimetry", "Requires extra barometer sensor on tag"],
            ["Bao et al. (2024) [12]", "UWB + Dual Baro KF", "±0.05 m Z precision", "Yes (2×BMP)", "Custom fusion lab", "Higher tag HW cost & HVAC pressure drift"],
            ["Majeed et al. (2024) [13]", "XGBoost NLOS Classifier", "CIR multi-class NLOS", "No", "Classification metrics", "Classifies NLOS; does not optimize anchors"],
            ["Wang et al. (2025) [18]", "Lévy-PSO UWB Layout", "NLOS occlusion aware", "No", "No DE hybrid / no Z-corr.", "Single metaheuristic; no public dataset proof"],
            ["This Work (2026) [10]", "A-DEPSO + COF-GDOP + Stage-2", "H=2.74m, VDOP, NLOS, Mount", "No", "Wilcoxon + 3,442 GitHub", "Unifies all 3 novelties with zero extra HW"],
        ],
        conclusion="Existing works treat anchor metaheuristics, coplanar VDOP control, obstacle NLOS, and residual Z correction in isolation—or add barometer hardware. None unify all three software-only novelties with dual-log public validation.",
        ps_alignment="Directly validates the novelty gap justifying PS-1 through PS-4.",
        font_size=7.0,
    )

    add_table_full(
        caption="Table 3. Comparison of Standalone DE, Standalone PSO, and Hybrid DE-PSO Literature in Localization",
        need="Directly answers why combining DE and PSO is theoretically justified and distinguishes our proposed A-DEPSO from prior hybrid DE-PSO papers.",
        col_defs=[
            "Paper (Year): Foundational or localization-specific DE/PSO/hybrid reference.",
            "Operator Combination: How DE and/or PSO operators are structured.",
            "Target Problem: What coordinates the optimizer solves (2D tag vs. 3D anchors).",
            "Budget Fairness & Adaptivity: Whether equal-NFE parity and stagnation switching are used.",
            "Difference vs. Proposed A-DEPSO: Key advancement introduced in this study.",
        ],
        headers=["Paper (Year)", "Operator Combination", "Target Problem", "Adaptive / Equal-NFE?", "Difference vs. Our A-DEPSO"],
        rows=[
            ["Storn & Price (1997) [7]", "Standalone DE", "General continuous opt.", "Baseline DE", "No velocity exploitation; slower in 24D"],
            ["Kennedy & Eberhart (1995) [14]", "Standalone PSO", "General continuous opt.", "Baseline PSO", "Lacks mutation; traps in coplanar basins"],
            ["Zhang & Xie (2003) [15]", "DEPSO (PSO + DE op.)", "Function benchmarks", "Fixed operator", "Not formulated for 3D UWB/VDOP/NLOS"],
            ["Pant et al. (2008) [17]", "Hybrid DE-PSO", "Global math functions", "Composite operator", "No geometric singularity or mounting terms"],
            ["Zhang et al. (2015) [20]", "PSODE (DV-Hop)", "2D WSN unknown nodes", "No equal-NFE ablation", "Solves tag coords, not 3D anchor layout"],
            ["Sujatha & Siddappa (2017) [21]", "DWPSO + DE", "2D WSN node coords", "No Wilcoxon testing", "No ceiling trap, Ray-AABB, or public UWB"],
            ["Han et al. (2020) [22]", "DE + social learning", "2D/3D DV-Hop nodes", "Hop-based WSN", "Not range-based UWB anchor deployment"],
            ["Proposed A-DEPSO [N1+N2]", "PSO + DE/cur-to-best", "3D UWB anchors (24D)", "Yes (stagnation + NFE=720)", "Low-ceiling VDOP + NLOS + wall-mount + stats"],
        ],
        conclusion="Prior DE-PSO hybrids prove strong theoretical synergy for multimodal localization, yet focus on 2D/DV-Hop tag estimation rather than constrained 3D UWB anchor deployment.",
        ps_alignment="Directly satisfies PS-2 and provides rigorous literature justification for combining DE + PSO.",
        font_size=7.2,
    )

    # =========================================================================
    # 3. METHODOLOGY (WITH RELATED WORKS UNDER METHODOLOGY)
    # =========================================================================
    add_h1("3. METHODOLOGY")

    add_h2("3.1 Related Works in Estimation and Statistical Rigor")
    add_para(
        "Prior 3D range-based positioning solvers split into closed-form Linear Least Squares (LLS) estimators—which "
        "eliminate quadratic norm terms by differencing anchor equations but amplify noise when geometry is poorly "
        "conditioned—and iterative Nonlinear Least Squares (NLS) estimators such as Gauss-Newton, Levenberg-Marquardt, "
        "and Trust Region Reflective (TRF) solvers that minimize exact Euclidean residuals inside physical box bounds [1], [4]. "
        "For evaluating metaheuristic anchor layouts, prior studies frequently report arithmetic means from a single "
        "random seed [16], [21]. Because positioning errors under NLOS and high VDOP exhibit heavy right-skewed tails, "
        "parametric averages alone are statistically fragile. We therefore adopt paired non-parametric Wilcoxon "
        "signed-rank testing [8] alongside Cohen's d effect size across identical test points and five random seeds."
    )

    add_h2("3.2 Two-Stage 3D Position Estimator (LLS + Bounded TRF NLLS)")
    add_para(
        "Let M anchors reside at known positions a_i = [x_i, y_i, z_i]^T ∈ R^3 (i = 1, ..., M) and let the unknown tag "
        "lie at p = [x, y, z]^T inside room bounds [0, Lx] × [0, Ly] × [0, Lz]. The measured UWB range is modeled as:"
    )
    add_equation("range_model", "d_i = max(0.01, ||p - a_i||_2 + b_i + eps_i),  eps_i ~ N(0, sigma_i^2)")
    add_para(
        "where b_i ≥ 0 is NLOS excess delay bias (zero under LOS) and ε_i ~ N(0, σ_i^2). Stage 1 forms a linear system "
        "A p_0 = b by subtracting the first anchor's squared range equation from i = 2, ..., M and solves p_0 = A^+ b "
        "via SVD pseudo-inverse. Stage 2 refines p_0 using bounded Trust Region Reflective (TRF) nonlinear least squares:"
    )
    add_equation("nlls", "p_hat = arg min_{p in [0,Lx]x[0,Ly]x[0,Lz]} sum_{i=1}^M (||p - a_i||_2 - d_i)^2")

    add_h2("3.3 GDOP, VDOP, and Proof of the Coplanar Ceiling Singularity")
    add_para(
        "Linearizing range equations around p yields unit line-of-sight direction vectors and Jacobian H ∈ R^{M×3}. "
        "Under zero-mean i.i.d. Gaussian ranging noise σ, the Fisher Information Matrix G and Cramér–Rao Lower Bound "
        "(CRLB) covariance satisfy:"
    )
    add_equation("fisher", "G = H^T H,  Q = G^{-1},  Cov(p_hat) >= sigma^2 Q")
    add_para("The geometric, horizontal, and vertical dilution-of-precision metrics follow directly from the diagonal of Q:")
    add_equation("dop", "GDOP = sqrt(Q_11 + Q_22 + Q_33),  HDOP = sqrt(Q_11 + Q_22),  VDOP = sqrt(Q_33)")
    add_para(
        "If all anchors are mounted on a uniform ceiling plane z_i = z_c, every unit direction vector simplifies to:"
    )
    add_equation("unit_vec", "u_i = (p - a_i)/||p - a_i||_2  =>  u_{i,z} = (z - z_c)/||p - a_i||_2")
    add_para(
        "As a target moves closer to the ceiling (z → z_c), u_{i,z} → 0 simultaneously for all anchors, driving "
        "G_33 = Σ u_{i,z}^2 → 0 and VDOP → ∞. Even near mid-height, all u_{i,z} share identical sign, inflating "
        "vertical error variance and inducing reflection ambiguity across the ceiling plane."
    )

    add_h2("3.4 Vectorized 3D Ray-AABB Obstacle NLOS Model (Slab Method)")
    add_para(
        "To realistically evaluate indoor blockages (PS-3), concrete structural pillars, metal shelving racks, and "
        "partition walls are modeled as 3D Axis-Aligned Bounding Boxes (AABBs) O_k = [x_min, x_max] × [y_min, y_max] "
        "× [z_min, z_max]. For every anchor–target segment r(t) = a_i + t(p − a_i), t ∈ [0, 1], our vectorized slab "
        "intersection engine computes exact entry/exit intervals [t_min, t_max] across all three axes simultaneously "
        "(verified 200/200 identical to scalar slab intersection). When t_min ≤ t_max, the ray is flagged NLOS, injecting "
        "material-specific positive excess delay bias (+0.45 m metal rack, +0.50 m partition, +0.55 m concrete pillar) "
        "and additional ranging variance σ_nlos = 0.12–0.14 m."
    )

    add_h2("3.5 Novelty 1: Adaptive Hybrid DE-PSO (A-DEPSO) with Stagnation Switching")
    add_para(
        "Our proposed A-DEPSO operates on a single unified population of size P = 20 in dimension D = 3N (24D for N = 8). "
        "Half of the initial population is seeded with alternating low/high elevations to prevent immediate coplanar "
        "collapse, while the other half is uniform random. At each iteration t ∈ {0, ..., T−1}, normalized progress "
        "ρ = t/(T−1) decays inertia w(t) = 0.90 − 0.50ρ and sets baseline DE mutation probability P_DE(t) = 0.65 − 0.30ρ "
        "(shifting smoothly from early global DE exploration to late PSO local exploitation). Whenever global-best "
        "improvement stalls for ≥ 4 consecutive iterations, P_DE surges by +0.30 (capped at 0.90), mutation scale F "
        "expands to [0.65, 1.0], and the worst 20% of particles undergo forced DE/current-to-best/1/bin rescue:"
    )
    add_code_block(
        "Algorithm 1: Adaptive Hybrid DE-PSO (A-DEPSO)  [Exact NFE = P * (T + 1)]\n"
        "Input : Room bounds [lb, ub], population P, iterations T, fitness J(.), stagnation limit S=4\n"
        "1. Seed P particles (50% vertically staggered, 50% uniform); evaluate J -> init pbest, gbest.\n"
        "2. For t = 0 to T-1:\n"
        "3.   w = 0.90 - 0.50*(t/(T-1));  p_de = 0.65 - 0.30*(t/(T-1))\n"
        "4.   If stagnation >= S: p_de = min(0.90, p_de + 0.30); F ~ U(0.65, 1.0); CR = 0.90\n"
        "     Else: F ~ U(0.45, 0.85); CR = 0.80\n"
        "5.   For i = 1 to P:   (EXACTLY 1 evaluation of J per particle per iteration -> fair NFE)\n"
        "6.     If U(0,1) < p_de OR (stagnation >= S AND pbest_score[i] >= P80(pbest_scores)):\n"
        "          Pick distinct r1, r2 != i\n"
        "          v_mut = pbest[i] + F*(gbest - pbest[i]) + F*(pbest[r1] - pbest[r2])\n"
        "          cand  = clip(binomial_crossover(pbest[i], v_mut, CR), lb, ub)   # DE/current-to-best/1/bin\n"
        "       Else:\n"
        "          vel[i] = clip(w*vel[i] + c1*r1*(pbest[i]-x[i]) + c2*r2*(gbest-x[i]), -vmax, vmax)\n"
        "          cand   = clip(x[i] + vel[i], lb, ub)                             # PSO exploitation\n"
        "7.     Evaluate score = J(cand); update pbest, gbest (elitist selection on DE steps).\n"
        "8.   Reset stagnation = 0 if gbest improved by > 1e-6 else stagnation += 1.\n"
        "Return: gbest unpacked into (N, 3) anchor coordinates and convergence trace."
    )

    add_h2("3.6 Novelty 2: Ceiling-Aware, Obstacle-NLOS & Mounting-Feasible Fitness (COF-GDOP)")
    add_para(
        "To directly solve PS-1 and PS-3 simultaneously, we formulate a unified 5-term constrained objective "
        "evaluated across obstacle-free 3D training targets {q_k}_{k=1}^{K}:"
    )
    add_equation(
        "cof_gdop",
        "J_COF(A) = mean(GDOP_LOS) + lambda_v*mean(VDOP_LOS) + lambda_95*P95(GDOP_LOS) + lambda_nlos*mean(f_NLOS) + lambda_m*Phi_mount(A) + Phi_sep(A) + Phi_obs(A)",
    )
    add_para(
        "Here, DOP terms are computed using only LOS-unblocked anchors whenever ≥ 4 LOS anchors exist (applying an "
        "explicit LOS-shortage penalty 1.8·max(0, 4 − M_LOS) otherwise). Φ_mount(A) equals the mean excess distance "
        "of anchors beyond a 0.50 m perimeter wall-mounting band—driving floating mid-air nodes onto real walls and "
        "columns. Φ_sep(A) prevents anchor clustering (< 1.0 m separation), and Φ_obs(A) forbids placing anchors "
        "inside concrete pillars or racks. Weights used uniformly across all rooms are: λ_v = 0.65, λ_95 = 0.25, "
        "λ_nlos = 4.00, λ_m = 0.50."
    )

    add_h2("3.7 Novelty 3: Physics-Guided Residual Bias Corrector (Zero Extra Hardware)")
    add_para(
        "Even with optimized anchor geometry, positive NLOS delays and low-ceiling VDOP leave systematic position "
        "biases. Instead of adding barometers [11], [12], Stage 2 trains a closed-form L2-regularized RBF-enhanced "
        "Ridge regression model strictly on Stage-1 physical telemetry x_f = [x_hat, y_hat, z_hat, GDOP, HDOP, VDOP, "
        "log(1+VDOP), VDOP/HDOP, d_mean, d_std, d_min, d_max, r_rms, r_max, r_mean, (n_NLOS)]. After z-score "
        "standardization (fit strictly on training data to prevent leakage), design matrix Φ = [1, X_s, exp(−γ||X_s − C||^2)] "
        "with K = 40–45 RBF centers yields the closed-form solution and corrected coordinates:"
    )
    add_equation("ridge", "W = (Phi^T Phi + alpha I)^{-1} Phi^T E,   p_corr = clip(p_hat - Phi W, Omega)")
    add_para(
        "This provides a fast, interpretable, dependency-free baseline directly transferable to XGBoost [9], [13] "
        "when waveform CIR logs are available."
    )

    add_h2("3.8 Statistical Hypothesis Testing Protocol")
    add_para(
        "All metaheuristic runs execute under strictly identical function-evaluation budgets (NFE = 720) across "
        "5 independent random seeds ({11, 22, 33, 44, 55}). Candidate topologies are compared against baselines on "
        "identical held-out target sets using the two-sided paired Wilcoxon signed-rank test [8] (α = 0.05) and "
        "standardized paired effect size Cohen's d = mean(Δe) / std(Δe), where negative d denotes error reduction "
        "relative to the baseline."
    )

    # =========================================================================
    # 4. SIMULATION SETUP (IMAGES & PUBLIC DATASETS ABOVE RESULTS)
    # =========================================================================
    add_h1("4. SIMULATION SETUP")
    add_para(
        "All simulations, visualizations, and statistical tests run inside our open-source Python FastAPI + Three.js "
        "WebGL 3D Indoor Localization Laboratory (live locally at http://127.0.0.1:8000 and hosted at [10]), updated "
        "to include Adaptive Hybrid DE-PSO (A-DEPSO) directly in the Optimization & Sensitivity Lab tab. Per structural "
        "guidelines, all simulation setup visuals (Figs. 2 and 3) and external public GitHub dataset specifications "
        "(Table 4) are presented prior to Results and Discussions."
    )

    add_figure(
        "fig0_simulation_web_setup.png",
        "Fig. 2. Live interactive 3D WebGL Simulation Laboratory dashboard in clean white paper mode showing Room A "
        "(10 m × 10 m × 9 ft), line-of-sight rays, anchor placement controls, and real-time 3D/Horizontal/Vertical error and GDOP/VDOP telemetry.",
        width_in=6.20,
        framed=True,
    )
    add_figure(
        "fig1_room_architectures_3d.png",
        "Fig. 3. Three standardized architectural room testbeds (Room A: 10×10 m, Room B: 16×11 m, Room C: 17×11 m), "
        "each with ceiling height strictly fixed at H = 9.0 ft (2.7432 m).",
        width_in=6.4,
    )

    add_table_full(
        caption="Table 4. Architectural Testbeds, Obstacles, and Publicly Available GitHub Benchmark Datasets",
        need="Documents every physical room dimension, obstacle configuration, and external public dataset log used in this study so all experiments are 100% reproducible.",
        col_defs=[
            "Environment / Dataset: Simulated room preset or external public GitHub UWB log.",
            "Dimensions (Lx × Ly × Lz): Physical span in metres (all simulated rooms fixed at 9 ft = 2.7432 m).",
            "Obstacles / Anchor Layout: Concrete pillars, metal racks, partitions, or real dataset anchor geometry.",
            "Samples / Frames: Number of held-out validation targets or synchronized ≥4-anchor UWB frames.",
            "Noise / NLOS Bias Model: Additive Gaussian noise σ and NLOS excess delay bias (or measured dataset σ).",
        ],
        headers=["Environment / Dataset", "Dimensions (m)", "Obstacles / Anchor Setup", "Samples / Frames", "Noise / Bias"],
        rows=[
            ["Room A (Square Lab)", "10.0 × 10.0 × 2.7432", "2 concrete pillars + 1 central metal rack", "60 val (300/120 N3)", "σ=0.05; +0.45–0.55 m NLOS"],
            ["Room B (Rectangular Hall)", "16.0 × 11.0 × 2.7432", "2 columns + 2 warehouse metal racks", "60 val targets", "σ=0.05; +0.45–0.55 m NLOS"],
            ["Room C (Elongated Corridor)", "17.0 × 11.0 × 2.7432", "2 pillars + 2 partition walls (h=2.35 m)", "60 val targets", "σ=0.05; +0.50–0.55 m NLOS"],
            ["AUVSL complex_out.csv [3]", "x∈[-1.3,2.7], y∈[-1.6,2.1]", "4 coplanar Decawave anchors (z≈0.145 m)", "1,324 frames", "Bias −0.029 m; σ=0.187 m"],
            ["AUVSL long_out.csv [3]", "x∈[-3.0,2.1], y∈[-2.2,2.8]", "4 coplanar Decawave anchors (z≈0.145 m)", "2,118 frames", "Bias −0.062 m; σ=0.198 m"],
        ],
        conclusion="Combining three progressively more occluded low-ceiling rooms (100–187 m^2) with 3,442 public Decawave MDEK1001 frames provides broad coverage across controlled and external real-world conditions.",
        ps_alignment="Directly establishes the external validity testbed for PS-4 and realistic occlusion environments for PS-3.",
        font_size=7.4,
    )

    add_table_full(
        caption="Table 5. Experimental Hyperparameters and Equal-NFE Metaheuristic Fairness Configuration",
        need="Guarantees reproducible, unbiased benchmarking by disclosing exact solver tolerances, population sizes, evaluation budgets, and fitness weights held fixed across DE, PSO, and A-DEPSO.",
        col_defs=[
            "Parameter Category: Logical subsystem (Estimator, Optimizer, COF-GDOP, Stage-2 Corrector).",
            "Parameter Name & Value: Exact setting used in scripts/run_novelty_experiments.py.",
            "Engineering Justification: Why this setting ensures fair comparison or physical realism.",
        ],
        headers=["Category", "Parameter & Value", "Engineering Justification"],
        rows=[
            ["Estimator", "LLS (SVD) + TRF NLLS (ftol=xtol=gtol=1e-7)", "Fast closed-form init + bounded physical refinement"],
            ["Optimizer Parity", "pop_size=20, max_iter=35, exact NFE=720/run", "Eliminates compute-budget bias across DE, PSO, A-DEPSO"],
            ["Multi-Seed Rigor", "5 seeds: {11, 22, 33, 44, 55}; α=0.05 Wilcoxon", "Measures variance & statistical reliability, not lucky runs"],
            ["A-DEPSO Schedule", "w: 0.90→0.40, p_de: 0.65→0.35 (+0.30 stall≥4)", "Balances early DE exploration & late PSO exploitation"],
            ["COF-GDOP Weights", "λ_v=0.65, λ_95=0.25, λ_nlos=4.00, λ_m=0.50", "Prioritizes NLOS clearance, Z stability, and wall-mounting"],
            ["Stage-2 Corrector", "RBF centers K=40–45, γ=0.05–0.06, ridge α=2–5", "Prevents overfitting; zero external ML library bloat"],
        ],
        conclusion="Holding NFE = 720 strictly equal across every metaheuristic ensures that any observed performance gain reflects algorithmic and objective quality—never extra compute.",
        ps_alignment="Guarantees scientific fairness for evaluating PS-2 and PS-3.",
        font_size=7.6,
    )

    # =========================================================================
    # 5. RESULTS AND DISCUSSIONS
    # =========================================================================
    add_h1("5. RESULTS AND DISCUSSIONS")

    # 5.1 Dual-Log Public GitHub Validation
    add_h2("5.1 Dual-Log Public GitHub Dataset Validation (3,442 Decawave UWB Frames)")
    add_table_full(
        caption="Table 6. Validation of 3D Estimator and Simulator Against Dual Public GitHub UWB Logs (AUVSL/UWB-Localization [3])",
        need="Proves that our website's solver and simulator produce physically legitimate results matching independent public Decawave MDEK1001 logs across 3,442 frames rather than arbitrary synthetic numbers.",
        col_defs=[
            "Dataset / Source: Public GitHub log vs. our simulator matched with identical anchors & measured σ.",
            "Frames & σ (m): Synchronized ≥4-anchor frames and empirical ranging std dev.",
            "3D Mean / RMSE / P95 (m): Overall 3D Euclidean positioning error statistics.",
            "XY Mean / RMSE (m): Horizontal floor-plane positioning error.",
            "Z Mean / RMSE (m): Vertical height estimation error.",
            "Mean GDOP / VDOP: Average geometric and vertical dilution of precision.",
        ],
        headers=["Dataset / Source", "Frames (σ)", "3D Mean", "3D RMSE", "P95 3D", "XY RMSE", "Z RMSE", "GDOP / VDOP"],
        rows=[
            ["complex_out.csv (Public [3])", "1,324 (0.187 m)", f"{lc['public_metrics']['mean_3d_m']:.4f}", f"{lc['public_metrics']['rmse_3d_m']:.4f}", f"{lc['public_metrics']['p95_3d_m']:.4f}", f"{lc['public_metrics']['rmse_xy_m']:.4f}", f"{lc['public_metrics']['rmse_z_m']:.4f}", f"{lc['public_metrics']['mean_gdop']:.1f} / {lc['public_metrics']['mean_vdop']:.1f}"],
            ["Simulator Matched (complex)", "1,324 (0.187 m)", f"{lc['sim_matched_metrics']['mean_3d_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_3d_m']:.4f}", f"{lc['sim_matched_metrics']['p95_3d_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_xy_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_z_m']:.4f}", "Matched"],
            ["long_out.csv (Public [3])", "2,118 (0.198 m)", f"{ll['public_metrics']['mean_3d_m']:.4f}", f"{ll['public_metrics']['rmse_3d_m']:.4f}", f"{ll['public_metrics']['p95_3d_m']:.4f}", f"{ll['public_metrics']['rmse_xy_m']:.4f}", f"{ll['public_metrics']['rmse_z_m']:.4f}", f"{ll['public_metrics']['mean_gdop']:.1f} / {ll['public_metrics']['mean_vdop']:.1f}"],
            ["Simulator Matched (long)", "2,118 (0.198 m)", f"{ll['sim_matched_metrics']['mean_3d_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_3d_m']:.4f}", f"{ll['sim_matched_metrics']['p95_3d_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_xy_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_z_m']:.4f}", "Matched"],
        ],
        conclusion="Across both independent trajectories (3,442 total frames), our simulator matches public horizontal RMSE within 1–3 cm (0.182–0.203 m vs. 0.211–0.213 m) and reproduces the exact coplanar vertical explosion (Z RMSE = 0.773–0.850 m, VDOP = 52.4–111.4).",
        benchmark="Aligns tightly with DW1000 literature benchmarks [4], [5]: horizontal RMSE ≈ 0.15–0.20 m while coplanar 3D RMSE inflates to 0.40–0.87 m due to severe VDOP.",
        ps_alignment="Fully satisfies PS-4 (external validity) and independently corroborates PS-1 (coplanar VDOP collapse) using third-party GitHub data.",
        font_size=7.2,
    )

    add_figure(
        "fig_public_validation_corrector.png",
        "Fig. 4. (a) Dual-log validation across 3,442 public AUVSL/UWB-Localization frames [3] showing matched XY RMSE and "
        "explosive coplanar Z error; (b) Stage-2 Physics-Guided residual bias correction (Novelty 3) on cross-trajectory "
        "public logs and obstructed Room A (zero extra hardware).",
        width_in=6.5,
    )

    # 5.2 Open-Room Baseline & Statistical Stalemate (Motivating NLOS Novelty)
    add_h2("5.2 Open-Room Strategy Benchmark and the Empty-Room Equivalence Finding")
    sb_a = cache["strategy_benchmark"]["room_a"]
    sb_rows = []
    for r in sb_a:
        ci = r.get("ci_rmse", [0, 0])
        sb_rows.append([
            r["strategy_name"], f"{r['mean_error']:.3f}", f"{r['median_error']:.3f}",
            f"{r['rmse']:.3f}", f"{r['p95_error']:.3f}", f"{r['max_error']:.3f}",
            f"{r['mean_gdop']:.2f}", f"{r['mean_vdop']:.2f}", f"[{ci[0]:.3f}, {ci[1]:.3f}]",
        ])

    add_table_full(
        caption="Table 7. Open-Room Anchor Placement Strategy Benchmark (Room A: 10×10×2.74 m, N = 8, σ = 0.05 m, LOS Only)",
        need="Establishes the clean, obstacle-free baseline across nine anchor topologies to quantify pure geometric effects before introducing pillars and NLOS blockages.",
        col_defs=[
            "Strategy Topology: Spatial arrangement of the 8 UWB anchors.",
            "Mean / Median / RMSE (m): Central tendency and squared-error accuracy over 40 stratified targets.",
            "P95 / Max (m): Tail worst-case 3D positioning errors.",
            "GDOP / VDOP: Mean geometric and vertical dilution factors.",
            "95% CI (RMSE): Bootstrap 95% confidence interval (B = 1,000 resamples).",
        ],
        headers=["Strategy Topology", "Mean", "Median", "RMSE", "P95", "Max", "GDOP", "VDOP", "95% CI (RMSE)"],
        rows=sb_rows,
        conclusion="Geometry strictly dominates anchor quantity: staggered Corner-Based placement achieves 0.075 m RMSE (GDOP = 1.72), whereas 8 Collinear anchors fail catastrophically (3.912 m RMSE, GDOP = 999).",
        benchmark="Under clean LOS with vertical staggering, our 0.075 m 3D RMSE outperforms uniform-ceiling DW1000 literature baselines (0.20–0.30 m [4], [5]) by 62–75%.",
        ps_alignment="Establishes the obstacle-free ceiling that exposes why pure LOS optimization alone is insufficient (PS-3).",
        font_size=7.3,
    )
    add_figure("fig2_strategy_benchmark_barchart.png", "Fig. 5. Open-room 3D RMSE and 95% bootstrap confidence intervals across topologies in Room A.", 5.9)

    pt_a = cache["paired_tests"]["room_a"]
    pt_rows = []
    for p in pt_a:
        sig = "Yes" if p["wilcoxon_pvalue"] < 0.05 else "No"
        verd = "Stat. Equivalent" if p["wilcoxon_pvalue"] >= 0.05 else ("Inferior" if p["mean_difference_m"] > 0 else "Superior")
        pt_rows.append([
            p["candidate_name"], f"{p['mean_difference_m']:+.4f}", f"{p['percentage_change']:+.1f}%",
            f"{p['wilcoxon_statistic']:.1f}", f"{p['wilcoxon_pvalue']:.4f}", f"{p['cohens_d']:+.2f}", sig, verd,
        ])

    add_table_full(
        caption="Table 8. Open-Room Paired Wilcoxon Hypothesis Tests vs. Staggered Corner Baseline (Room A, LOS Only)",
        need="Prevents false optimization claims by testing whether small RMSE gaps in open LOS rooms are statistically significant rather than random sampling noise.",
        col_defs=[
            "Candidate Strategy: Topology compared pairwise against staggered Corner-Based placement.",
            "Mean Diff (m) & % Change: Signed difference (negative = better than corners).",
            "Wilcoxon W & p: Two-sided non-parametric signed-rank statistic and p-value [8].",
            "Cohen's d: Standardized effect size (|d|<0.2 negligible, ~0.5 medium, ≥0.8 large).",
            "Verdict: Formal hypothesis decision at α = 0.05.",
        ],
        headers=["Candidate Strategy", "Mean Diff (m)", "% Change", "W", "p-value", "Cohen's d", "p<0.05?", "Verdict"],
        rows=pt_rows,
        conclusion="In empty LOS rooms, DE vs. Corners yields p = 0.1221 (Cohen's d = −0.20, negligible)—proving statistical equivalence—while Coplanar Ceiling is significantly inferior (p = 0.0083).",
        benchmark="Directly exposes why single-seed metaheuristic claims without Wilcoxon tests [8] can overstate gains in obstacle-free rooms.",
        ps_alignment="Empirically motivates PS-3: optimization becomes decisively necessary only once real indoor obstacles (NLOS) and mounting constraints are modeled.",
        font_size=7.3,
    )

    # 5.3 Obstructed Rooms: DE vs PSO vs Hybrid A-DEPSO vs A-DEPSO + COF-GDOP
    add_h2("5.3 Equal-NFE Metaheuristic Benchmark in Obstructed Low-Ceiling Rooms (Novelties 1 & 2)")
    t9_rows = []
    for rkey, rlbl in [("room_a", "Room A"), ("room_b", "Room B"), ("room_c", "Room C")]:
        rb = nov["room_benchmarks_nlos"][rkey]
        t9_rows.append([f"{rlbl}: Coplanar Ceiling", "—", f"{rb['coplanar_ceiling']['rmse_3d']:.3f}", f"{rb['coplanar_ceiling']['p95_3d']:.3f}", f"{rb['coplanar_ceiling']['rmse_xy']:.3f}", f"{rb['coplanar_ceiling']['rmse_z']:.3f}", f"{rb['coplanar_ceiling']['mean_gdop']:.2f}/{rb['coplanar_ceiling']['mean_vdop']:.2f}", f"{rb['coplanar_ceiling']['nlos_blocked_pct']:.1f}%", f"{rb['coplanar_ceiling']['mount_penalty_m']:.3f}"])
        t9_rows.append([f"{rlbl}: Corner Staggered", "—", f"{rb['corner_staggered']['rmse_3d']:.3f}", f"{rb['corner_staggered']['p95_3d']:.3f}", f"{rb['corner_staggered']['rmse_xy']:.3f}", f"{rb['corner_staggered']['rmse_z']:.3f}", f"{rb['corner_staggered']['mean_gdop']:.2f}/{rb['corner_staggered']['mean_vdop']:.2f}", f"{rb['corner_staggered']['nlos_blocked_pct']:.1f}%", f"{rb['corner_staggered']['mount_penalty_m']:.3f}"])
        for skey, slbl in [("de_gdop", "Standalone DE (GDOP)"), ("pso_gdop", "Standalone PSO (GDOP)"), ("depso_gdop", "A-DEPSO (GDOP) [N1]"), ("depso_cof", "A-DEPSO+COF [N1+N2]*")]:
            s = rb[skey]
            t9_rows.append([f"{rlbl}: {slbl}", "720", f"{s['rmse_3d_mean']:.3f}±{s['rmse_3d_std']:.2f}", f"{s['p95_3d']:.3f}", f"{s['rmse_xy']:.3f}", f"{s['rmse_z']:.3f}", f"{s['mean_gdop']:.2f}/{s['mean_vdop']:.2f}", f"{s['nlos_blocked_pct']:.1f}%", f"{s['mount_penalty_m']:.3f}"])

    add_table_full(
        caption="Table 9. Equal-NFE Metaheuristic Benchmark Across Obstructed Rooms A, B, and C (5 Seeds, NFE = 720, N = 8)",
        need="Provides the core novelty proof: compares standalone DE, standalone PSO, GDOP-only Hybrid A-DEPSO (ablation isolating Novelty 1), and full A-DEPSO+COF-GDOP (Novelties 1 & 2) under identical compute budgets and realistic Ray-AABB obstacles.",
        col_defs=[
            "Room & Method: Room preset and evaluated baseline or optimizer (* denotes full proposed method).",
            "NFE: Exact objective function evaluations per run (held strictly equal at 720).",
            "3D RMSE (m): Mean (± std across 5 seeds) 3D localization RMSE on 60 unseen obstacle-free targets.",
            "P95 3D (m): Mean 95th-percentile worst-case 3D error.",
            "XY / Z RMSE (m): Horizontal vs. vertical RMSE decomposition.",
            "GDOP / VDOP: Mean geometric and vertical dilution across validation points.",
            "NLOS %: Percentage of anchor–target rays blocked by pillars, racks, or partitions.",
            "Mount Pen. (m): Mean distance of anchors outside the 0.50 m wall-mounting band (0 = fully wall-mountable).",
        ],
        headers=["Room & Method", "NFE", "3D RMSE (m)", "P95", "XY", "Z", "GDOP/VDOP", "NLOS %", "Mount (m)"],
        rows=t9_rows,
        conclusion="Proposed A-DEPSO+COF-GDOP achieves the lowest 3D RMSE and lowest NLOS blockage among ALL mountable strategies in every room: 0.618 m (Room A), 0.793 m (Room B), and 0.857 m (Room C)—cutting Corner NLOS blockage from 45.8–58.5% down to 34.5–46.2% with near-zero mounting penalty (0.000–0.131 m). Notably, Coplanar Ceiling exhibits deceptively lower raw RMSE inside obstructed rooms solely because its elevated z = 2.70 m plane passes over 2.15–2.35 m racks while violating wall-mount feasibility (0.588–0.662 m floating penalty) and suffering severe geometric dilution (VDOP = 11.55 in Room B, 7× worse than A-DEPSO+COF-GDOP's 1.66).",
        benchmark="Extends Pan et al. [16] (standalone DE) and Wang et al. [18] (PSO) by demonstrating that combining A-DEPSO with multi-objective COF-GDOP beats both standalone DE (3.6–11.9%) and standalone PSO (9.3–19.5%) at identical NFE.",
        ps_alignment="Directly proves PS-2 (hybrid beats standalone PSO/DE) and PS-3 (breaks open-room p = 0.1221 stalemate in real obstructed facilities with wall-mountable solutions).",
        font_size=6.9,
    )

    add_figure(
        "fig_depso_convergence.png",
        "Fig. 6. Equal-NFE objective convergence curves (5-seed average, NFE = 720) comparing Standalone DE, "
        "Standalone PSO, and Hybrid A-DEPSO across Rooms A, B, and C. Notice PSO stalls early while A-DEPSO matches or surpasses DE rapidly.",
        width_in=6.6,
    )
    add_figure(
        "fig_nlos_floorplan_comparison.png",
        "Fig. 7. Obstructed Room A floorplan comparing (a) Staggered Corner Baseline (blinded by SW/NE pillars and central rack: "
        "NLOS = 45.8%, RMSE = 0.790 m) versus (b) Proposed A-DEPSO+COF-GDOP (wall-mounted anchors shifted around obstacles: "
        "NLOS = 34.5%, RMSE = 0.618 m).",
        width_in=6.5,
    )

    # Table 10: Wilcoxon tests for Proposed A-DEPSO + COF-GDOP in Obstructed Rooms
    t10_rows = []
    for rkey, rlbl in [("room_a", "Room A"), ("room_b", "Room B"), ("room_c", "Room C")]:
        wc = nov["room_benchmarks_nlos"][rkey]["wilcoxon_cof_vs"]
        for ckey, clbl in [("corner_staggered", "Corner Staggered"), ("de_gdop", "Standalone DE (GDOP)"), ("pso_gdop", "Standalone PSO (GDOP)"), ("depso_gdop", "A-DEPSO (GDOP only)")]:
            w = wc[ckey]
            t10_rows.append([
                f"{rlbl}: vs. {clbl}", f"{w['mean_diff_m']:+.4f}", f"{w['pct_change']:+.1f}%",
                f"{w['wilcoxon_w']:.1f}", f"{w['wilcoxon_p']:.5f}", f"{w['cohens_d']:+.3f}",
                "Yes" if w["significant_005"] else "No",
            ])

    add_table_full(
        caption="Table 10. Paired Wilcoxon Signed-Rank Tests: Proposed A-DEPSO+COF-GDOP vs. Baselines (Rooms A, B, C)",
        need="Rigorously confirms whether the accuracy improvements achieved by A-DEPSO+COF-GDOP in obstructed rooms (Table 9) are statistically significant across every room and baseline.",
        col_defs=[
            "Comparison: Room and baseline strategy tested against A-DEPSO+COF-GDOP (5-seed paired error vector, T = 60 targets).",
            "Mean Diff (m) & % Change: Negative values indicate error reduction achieved by our proposed method.",
            "Wilcoxon W & p-value: Two-sided non-parametric test statistic and significance probability [8].",
            "Cohen's d: Standardized paired effect size.",
            "Sig. (α=0.05): Indicates statistically decisive win (p < 0.05).",
        ],
        headers=["Comparison (A-DEPSO+COF vs.)", "Mean Diff (m)", "% Change", "W", "p-value", "Cohen's d", "Sig.?"],
        rows=t10_rows,
        conclusion="A-DEPSO+COF-GDOP significantly beats Staggered Corners (p ≤ 0.0014, −17.8% to −21.9%), Standalone PSO (p ≤ 0.0027, −8.6% to −21.1%), and GDOP-only A-DEPSO (p ≤ 0.0035, −9.3% to −15.6%) in ALL three rooms, and significantly beats Standalone DE in both larger rooms (Room B: p = 0.0067; Room C: p = 0.0004).",
        benchmark="Reverses the open-room p = 0.1221 equivalence result from Table 8, proving that obstacle-aware hybrid optimization delivers statistically decisive wins precisely in real cluttered rooms.",
        ps_alignment="Statistically seals PS-2 and PS-3 across all three architectural scales.",
        font_size=7.2,
    )

    # 5.4 Vertical Stagger Sweep
    add_h2("5.4 Vertical Stagger Threshold Analysis (Breaking the Coplanar Ceiling Trap)")
    st_rows = [
        [f"{r['delta_z_m']:.2f}", f"{r['z_low_m']:.2f} / {r['z_high_m']:.2f}", f"{r['rmse_3d_m']:.4f}", f"{r['rmse_xy_m']:.4f}", f"{r['rmse_z_m']:.4f}", f"{r['mean_gdop']:.2f}", f"{r['mean_vdop']:.2f}"]
        for r in nov["vertical_stagger_sweep"]
    ]
    add_table_full(
        caption="Table 11. Vertical Anchor Stagger Threshold Sweep (Room A, H = 2.7432 m, N = 8, σ = 0.05 m)",
        need="Quantifies the exact minimum vertical height difference Δz = z_high − z_low needed between alternating corner anchors to eliminate the Coplanar Ceiling Trap without purchasing barometer hardware.",
        col_defs=[
            "Δz (m): Vertical separation between low-tier and high-tier anchors (0.00 m = fully coplanar ceiling).",
            "z_low / z_high (m): Installed heights of the two alternating anchor tiers.",
            "3D / XY / Z RMSE (m): Localization RMSE decomposition across 60 open-room targets.",
            "Mean GDOP / VDOP: Geometric and vertical dilution factors.",
        ],
        headers=["Δz (m)", "z_low / z_high", "3D RMSE", "XY RMSE", "Z RMSE", "GDOP", "VDOP"],
        rows=st_rows,
        conclusion="At Δz = 0.00 m, VDOP explodes to 12.16 (note: bounded solver clipping at the ceiling masks mirror-flip Z error to 0.126 m; at shallow stagger Δz = 0.25 m, noise pushes estimates off the ceiling producing 0.599 m Z RMSE). Introducing Δz = 0.50 m drops VDOP below 3.0 (2.89); Δz ≥ 1.00 m yields VDOP = 2.26 and Z RMSE = 0.114 m; full stagger Δz = 2.24 m achieves VDOP = 1.51 (−87.6%) and Z RMSE = 0.060 m.",
        benchmark="Achieves sub-6 cm vertical RMSE with pure UWB—comparable to dual-barometer fusion (±0.05 m [12]) at ZERO extra wearable tag hardware cost.",
        ps_alignment="Directly quantifies and solves PS-1 with an actionable rule of thumb for installers (Δz ≥ 1.0 m).",
        font_size=7.4,
    )
    add_figure("fig_vertical_stagger_vdop.png", "Fig. 8. Vertical anchor stagger Δz versus horizontal/vertical RMSE and mean VDOP (H = 2.7432 m).", 5.8)

    # 5.5 Anchor Scaling & Ablation
    add_h2("5.5 Anchor Network Densification Scaling and Single-Node Fault Tolerance")
    as_rows = []
    for rkey, rlbl in [("room_a", "Room A"), ("room_b", "Room B")]:
        prev = None
        for r in cache["anchor_scaling"][rkey]:
            delta = "Baseline" if prev is None else f"{r['rmse']-prev:+.3f} ({(r['rmse']-prev)/prev*100:+.1f}%)"
            prev = r["rmse"]
            as_rows.append([rlbl, f"N={r['n_anchors']}", f"{r['mean_error']:.3f}", f"{r['rmse']:.3f}", f"{r['p95_error']:.3f}", f"{r['mean_gdop']:.2f}", delta])

    add_table_full(
        caption="Table 12. Anchor Network Densification Scaling (Staggered Corners, N = 4, 5, 6, 8; σ = 0.05 m)",
        need="Determines the cost-optimal anchor count so installers do not over-buy UWB hardware or congest radio airtime once diminishing returns begin.",
        col_defs=[
            "Room & N: Architectural testbed and number of deployed anchors.",
            "Mean / RMSE / P95 (m): Positioning error distribution over 40 targets.",
            "Mean GDOP: Average geometric dilution factor.",
            "ΔRMSE vs. Prev: Marginal error change relative to the preceding smaller anchor count.",
        ],
        headers=["Room", "Anchors", "Mean", "RMSE", "P95", "GDOP", "ΔRMSE vs. Prev"],
        rows=as_rows,
        conclusion="Adding a 5th anchor gives strong immediate fault tolerance (breaking minimal N=4 fragility), and scaling to N=6 cuts Room B RMSE by −19.9% (0.146 → 0.117 m). Beyond N=6–8, accuracy gains obey diminishing 1/√N returns.",
        benchmark="Consistent with commercial DW1000/MDEK1001 deployment practice (4–8 anchors per cell) [2], [6].",
        ps_alignment="Supports cost-effective practical deployment alongside PS-1 and PS-3.",
        font_size=7.4,
    )
    add_figure("fig4_anchor_count_elbow.png", "Fig. 9. Anchor network densification elbow curve (N = 4, 5, 6, 8) illustrating diminishing returns.", 5.6)

    ab_rows = [
        [f"Omit Anchor {it['removed_anchor_idx']}", f"{it['new_rmse']:.4f}", f"{it['delta_rmse']:+.4f}", f"{it['new_gdop']:.2f}", f"{it['impact_level']}"]
        for it in cache["ablation"]["ablations"][:4]
    ]
    add_table_full(
        caption="Table 13. Leave-One-Out Single-Node Fault Tolerance / Ablation (Room A, N = 8 → 7)",
        need="Tests system resilience when one physical anchor loses power or is completely occluded (turning an 8-anchor network into 7 active nodes).",
        col_defs=[
            "Ablation Case: Which corner anchor index is removed from the 8-anchor layout (N = 8 → 7).",
            "New RMSE (m) & ΔRMSE (m): Resulting 3D RMSE and degradation versus the intact 8-anchor baseline (0.0749 m).",
            "New GDOP: Resulting geometric dilution factor.",
            "Impact Level: Qualitative reliability classification.",
        ],
        headers=["Ablation Case", "New RMSE (m)", "ΔRMSE (m)", "New GDOP", "Impact"],
        rows=ab_rows,
        conclusion="Removing any single anchor increases RMSE by only ~0.03 m, preserving sub-11 cm 3D accuracy—unlike a minimal 4-anchor setup (N = 4 → 3), which suffers 100% 3D positioning failure upon any single-node outage.",
        benchmark="Meets industrial redundancy expectations [1], [6] without requiring duplicate hardware layers.",
        ps_alignment="Confirms operational robustness of the optimized 8-anchor topology in PS-3.",
        font_size=7.5,
    )
    add_figure("fig8_ablation_and_sensitivity.png", "Fig. 10. Leave-one-out anchor ablation impact and coordinate perturbation sensitivity.", 5.6)

    # 5.6 Novelty 3: Physics-Guided Residual Bias Corrector
    add_h2("5.6 Stage-2 Physics-Guided Residual Bias Correction (Novelty 3)")
    c_rows = [
        ["AUVSL: complex → long [3] (Z)", f"{t_cl['stage1_rmse_z_m']:.4f}", f"{t_cl['corrected_rmse_z_m']:.4f}", f"{t_cl['wilcoxon_z']['pct_change']:+.1f}%", f"{t_cl['wilcoxon_z']['wilcoxon_p']:.5f}", "Cross-trajectory real log*"],
        ["AUVSL: long → complex [3] (Z)", f"{t_lc['stage1_rmse_z_m']:.4f}", f"{t_lc['corrected_rmse_z_m']:.4f}", f"{t_lc['wilcoxon_z']['pct_change']:+.1f}%", f"{t_lc['wilcoxon_z']['wilcoxon_p']:.5f}", "Cross-trajectory real log*"],
        ["Room A NLOS: Coplanar (3D)", f"{cr_a['coplanar_ceiling']['stage1_rmse_3d']:.4f}", f"{cr_a['coplanar_ceiling']['stage2_rmse_3d']:.4f}", f"{cr_a['coplanar_ceiling']['wilcoxon_3d']['pct_change']:+.1f}%", f"{cr_a['coplanar_ceiling']['wilcoxon_3d']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
        ["Room A NLOS: Coplanar (Z)", f"{cr_a['coplanar_ceiling']['stage1_rmse_z']:.4f}", f"{cr_a['coplanar_ceiling']['stage2_rmse_z']:.4f}", f"{cr_a['coplanar_ceiling']['wilcoxon_z']['pct_change']:+.1f}%", f"{cr_a['coplanar_ceiling']['wilcoxon_z']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
        ["Room A NLOS: Corner (3D)", f"{cr_a['corner_staggered']['stage1_rmse_3d']:.4f}", f"{cr_a['corner_staggered']['stage2_rmse_3d']:.4f}", f"{cr_a['corner_staggered']['wilcoxon_3d']['pct_change']:+.1f}%", f"{cr_a['corner_staggered']['wilcoxon_3d']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
        ["Room A NLOS: A-DEPSO+COF (3D)", f"{cr_a['depso_cof']['stage1_rmse_3d']:.4f}", f"{cr_a['depso_cof']['stage2_rmse_3d']:.4f}", f"{cr_a['depso_cof']['wilcoxon_3d']['pct_change']:+.1f}%", f"{cr_a['depso_cof']['wilcoxon_3d']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
        ["Room A NLOS: A-DEPSO+COF (Z)", f"{cr_a['depso_cof']['stage1_rmse_z']:.4f}", f"{cr_a['depso_cof']['stage2_rmse_z']:.4f}", f"{cr_a['depso_cof']['wilcoxon_z']['pct_change']:+.1f}%", f"{cr_a['depso_cof']['wilcoxon_z']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
    ]
    add_table_full(
        caption="Table 14. Stage-1 NLLS vs. Stage-2 Physics-Guided Residual Bias Corrector (Zero Extra Hardware)",
        need="Quantifies how effectively the Stage-2 RBF-Ridge corrector removes systematic NLOS and low-ceiling Z-axis biases on strictly unseen held-out data without data leakage or extra barometer sensors.",
        col_defs=[
            "Scenario & Metric: Cross-trajectory public UWB log or obstructed Room A layout (3D or Z RMSE).",
            "Stage-1 RMSE (m): Classical LLS+TRF NLLS error before correction.",
            "Stage-2 RMSE (m): Error after subtracting learned physical-telemetry residual bias.",
            "% Change & Wilcoxon p: Mean error shift and paired signed-rank significance [8].",
            "Split / Note: *Caveat: AUVSL Jackal is a planar ground robot (nearly constant tag height z); near-zero corrected Z RMSE reflects planar-height recovery rather than arbitrary-3D generalization.",
        ],
        headers=["Scenario & Metric", "Stage-1", "Stage-2", "% Δ Mean", "Wilcoxon p", "Evaluation Split"],
        rows=c_rows,
        conclusion="On fully 3D obstructed Room A targets (120 unseen points spanning 0.25–2.50 m height), Stage-2 Physics-Guided correction slashes 3D RMSE by 53.8–57.0% (A-DEPSO+COF: 0.6917 → 0.2975 m; Z RMSE: 0.5959 → 0.2573 m, p < 0.0001). On the cross-trajectory AUVSL ground-robot logs, Z bias is virtually eliminated (0.773 → 0.008 m and 0.849 → 0.003 m), demonstrating practical bias recovery for planar AGVs.",
        benchmark="Complements ML NLOS classifiers such as Majeed et al. [13] (XGBoost [9]) by directly regressing 3D coordinate residuals from Stage-1 geometric telemetry without requiring raw CIR waveforms.",
        ps_alignment="Directly solves PS-4 (suppressing residual Z/3D bias with zero extra tag hardware) and delivers an end-to-end two-stage solution.",
        font_size=7.1,
    )

    # 5.7 Master Problem-Statement Achievement Matrix
    add_h2("5.7 Master Problem-Statement-to-Achievement Verification Matrix")
    add_table_full(
        caption="Table 15. End-to-End Verification: What We Achieved Compared to the Problem Statement",
        need="Directly answers the overarching evaluation question—'What are we achieving by producing these results?'—by summarizing exact before-vs-after quantitative gains against every clause of the Problem Statement (PS-1 through PS-4).",
        col_defs=[
            "Clause: Original problem statement challenge.",
            "Before (Baseline Failure): Error or flaw prior to our novelties.",
            "After (Our Framework): Result produced by our implemented novelties.",
            "Verified Quantitative Achievement: Exact measured gain with statistical significance.",
        ],
        headers=["Clause", "Before (Baseline)", "After (Proposed)", "Verified Achievement"],
        rows=[
            ["PS-1", "Coplanar VDOP = 12.16 (sim), 52–111 (AUVSL)", "Stagger Δz ≥ 1.0–2.24 m (VDOP = 1.51–2.26)", "−87.6% VDOP; Z RMSE = 0.060 m (no barometer)"],
            ["PS-2", "PSO stalls early; DE slower in 24D", "Adaptive Hybrid A-DEPSO (equal NFE=720)", "Beats PSO by 9.3–19.5% (p ≤ 0.0027) in all 3 rooms"],
            ["PS-3", "Empty-room p=0.1221; Corner NLOS 45.8–58.5%", "A-DEPSO+COF-GDOP (mountable + NLOS)", "−14.0 to −21.9% RMSE vs. Corner (p ≤ 0.0014); NLOS −8 to −12 pp"],
            ["PS-4", "Obstructed 3D RMSE = 0.692 m; unverified sim", "Stage-2 Corrector + 3,442 GitHub frames", "−57.0% 3D RMSE (0.692→0.298 m, p<0.0001); XY matched ~2 cm"],
        ],
        conclusion="Every single clause of the Problem Statement is resolved quantitatively, reproducibly, and statistically without adding any extra hardware sensors to mobile UWB tags.",
        ps_alignment="Complete end-to-end proof linking Problem Statement → 3 Novelties → Measured Achievements.",
        font_size=7.4,
    )

    # =========================================================================
    # 6. CONCLUSION (ELABORATED)
    # =========================================================================
    add_h1("6. CONCLUSION")
    add_para(
        "This research addressed a persistent barrier in real-world three-dimensional (3D) Ultra-Wideband (UWB) indoor "
        "localization: low architectural ceiling heights (H = 2.7432 m / 9 ft) coupled with indoor obstructions (concrete "
        "pillars, shelving racks, and partitions) degrade vertical positioning accuracy severely, while existing "
        "metaheuristic placement approaches frequently overlook premature convergence, installability, statistical "
        "rigor, and external dataset validation. By building a reproducible Python + Three.js WebGL simulation "
        "laboratory [10] and implementing three concrete software-only novelties, we systematically resolved all four "
        "clauses of the Problem Statement (PS-1 through PS-4) without adding expensive barometer or IMU hardware to "
        "user tags."
    )
    add_para("The major substantiated conclusions and achievements of this study are summarized as follows:")
    add_bullet("1. Eliminating the Coplanar Ceiling Trap (PS-1):", "Theoretical analysis and dual-log public validation (VDOP = 52.35–111.40, Z RMSE = 0.773–0.850 m across 3,442 Decawave frames [3]) confirm that flat coplanar anchor layouts severely destabilize Z-axis estimation. Our vertical stagger sweep (Table 11, Fig. 8) provides installers with a clear quantitative rule: staggering alternating anchors by Δz ≥ 1.0 m drops VDOP to 2.26, and full floor-to-ceiling staggering (Δz = 2.24 m) reduces VDOP by 87.6% (to 1.51) and vertical RMSE to 0.060 m—rivaling dual-barometer systems [12] at zero extra tag cost.")
    add_bullet("2. Synergy of Adaptive Hybrid DE-PSO Under Fair Budgets (PS-2):", "Directly addressing why combining DE and PSO matters, our literature synthesis (Table 3) and equal-NFE (720) 5-seed benchmarks show that PSO suffers early stagnation on multimodal 24D anchor landscapes, whereas DE explores effectively but converges more gradually. Our stagnation-triggered Adaptive Hybrid A-DEPSO couples both strengths, and when paired with COF-GDOP consistently outperforms standalone PSO by 9.3–19.5% (p ≤ 0.0027 across all three rooms) and standalone DE by 3.6–11.9% (statistically significant in Rooms B and C: p ≤ 0.0067).")
    add_bullet("3. Breaking the Empty-Room Stalemate with Obstacle-Aware Feasibility (PS-3):", "Whereas open LOS rooms render pure optimization statistically equivalent to staggered corners (Wilcoxon p = 0.1221, Table 8), realistic occluded rooms expose corner blinding (45.8–58.5% NLOS rays). Our proposed 5-term COF-GDOP objective inside A-DEPSO slashes 3D RMSE by 14.0–21.9% versus staggered corners (p ≤ 0.0014 in all three rooms) and cuts NLOS blockage down to 34.5–46.2% while enforcing perimeter wall-mounting feasibility (0.000–0.131 m penalty, vs. 0.588–0.662 m for floating coplanar layouts).")
    add_bullet("4. Physics-Guided Residual Correction and External Benchmark Legitimacy (PS-4):", "Our Stage-1 estimator matched both public GitHub AUVSL logs within 1–3 cm horizontally (0.182–0.203 m vs. 0.211–0.213 m simulated). Adding the leak-free Stage-2 RBF-Ridge residual corrector cut obstructed Room A 3D RMSE by 53.8–57.0% (A-DEPSO+COF: 0.6917 m → 0.2975 m; Z RMSE: 0.5959 m → 0.2573 m, p < 0.0001) and reduced cross-trajectory Z error on the planar AUVSL ground robot from 0.773–0.849 m down to <0.01 m.")
    add_para(
        "Practical Deployment Guidelines: For open, unobstructed low-ceiling rooms, staggered perimeter corner "
        "placement with N = 6–8 anchors and Δz ≥ 1.0 m delivers near-optimal accuracy with minimal cabling complexity "
        "and single-node fault tolerance (ΔRMSE ≈ 0.03 m under outage). For cluttered industrial warehouses or labs "
        "with pillars and metal racks, engineers should deploy A-DEPSO+COF-GDOP to steer mountable anchors around "
        "blind spots, paired with Stage-2 residual bias correction to cut residual NLOS error roughly in half."
    )
    add_para(
        "Honest Limitations and Future Work: Three limitations define clear next steps toward a top-tier journal "
        "extension: (1) while validated against 3,442 public ROS/Decawave frames [3], future experiments should evaluate "
        "full 3D arbitrary-height hardware trajectories such as Bregar's Zenodo DW1000 dataset [2] (since the AUVSL "
        "Jackal robot travels at nearly constant ground height); (2) static AABB obstacles should be expanded to "
        "dynamic human body shadowing and curved/metallic multipath reflections; and (3) when raw Channel Impulse "
        "Response (CIR) waveforms are available, benchmarking Stage-2 RBF-Ridge directly against XGBoost [9], [13] "
        "and LightGBM models will further enhance NLOS error recovery under severe multipath."
    )

    # =========================================================================
    # REFERENCES (100% VERIFIED)
    # =========================================================================
    add_h1("REFERENCES")
    refs = [
        '[1]  F. Zafari, A. Gkelias, and K. K. Leung, "A survey of indoor localization systems and technologies," IEEE Commun. Surveys Tuts., vol. 21, no. 3, pp. 2568–2599, 2019, doi: 10.1109/COMST.2019.2911558.',
        '[2]  K. Bregar, "Indoor UWB positioning and position tracking data set," Scientific Data, vol. 10, Oct. 2023, doi: 10.1038/s41597-023-02639-5.',
        '[3]  AUVSL (Autonomous Unmanned Vehicle Systems Lab), "Jackal ad-hoc ultra-wideband localization (Decawave MDEK1001 UWB dataset: complex_out.csv and long_out.csv)," GitHub Repository. Available: https://github.com/AUVSL/UWB-Localization',
        '[4]  N. Zhou, M. Si, D. Li, C. K. Seow, and J. Mi, "An indoor UWB 3D positioning method for coplanar base stations," Sensors, vol. 22, no. 24, Art. no. 9634, Dec. 2022, doi: 10.3390/s22249634.',
        '[5]  M. Delamare, R. Boutteau, X. Savatier, and N. Iriart, "Static and dynamic evaluation of an UWB localization system for industrial applications," Sci, vol. 2, no. 2, Art. no. 23, Apr. 2020, doi: 10.3390/sci2020023.',
        '[6]  P. Grasso, M. S. Innocente, J. J. Tai, O. Haas, and A. M. Dizqah, "Analysis and accuracy improvement of UWB-TDoA-based indoor positioning system," Sensors, vol. 22, no. 23, Art. no. 9136, Nov. 2022, doi: 10.3390/s22239136.',
        '[7]  R. Storn and K. Price, "Differential evolution – A simple and efficient heuristic for global optimization over continuous spaces," J. Global Optim., vol. 11, no. 4, pp. 341–359, 1997, doi: 10.1023/A:1008202821328.',
        '[8]  F. Wilcoxon, "Individual comparisons by ranking methods," Biometrics Bulletin, vol. 1, no. 6, pp. 80–83, Dec. 1945, doi: 10.2307/3001968.',
        '[9]  T. Chen and C. Guestrin, "XGBoost: A scalable tree boosting system," in Proc. 22nd ACM SIGKDD Int. Conf. Knowl. Discovery Data Mining (KDD), 2016, pp. 785–794, doi: 10.1145/2939672.2939785.',
        '[10] R. V. S., "3D indoor localization & anchor placement simulation laboratory," GitHub Repository. Available: https://github.com/inigar23/indoor-localization',
        '[11] M. Si, Y. Wang, N. Zhou, C. Seow, and H. Siljak, "A hybrid indoor altimetry based on barometer and UWB," Sensors, vol. 23, no. 9, Art. no. 4180, May 2023, doi: 10.3390/s23094180.',
        '[12] L. Bao, K. Li, J. Lee, W. Dong, W. Li, K. Shin, and W. Kim, "An enhanced indoor three-dimensional localization system with sensor fusion based on ultra-wideband ranging and dual barometer altimetry," Sensors, vol. 24, no. 11, Art. no. 3341, May 2024, doi: 10.3390/s24113341.',
        '[13] A. F. Majeed, R. Arsat, M. A. Baharudin, N. M. A. Latiff, and A. Albaidhani, "XGBoost based multiclass NLOS channels identification in UWB indoor positioning system," Comput. Syst. Sci. Eng., 2024, doi: 10.32604/csse.2024.058741.',
        '[14] J. Kennedy and R. Eberhart, "Particle swarm optimization," in Proc. IEEE Int. Conf. Neural Networks (ICNN), vol. 4, 1995, pp. 1942–1948, doi: 10.1109/ICNN.1995.488968.',
        '[15] W.-J. Zhang and X.-F. Xie, "DEPSO: Hybrid particle swarm with differential evolution operator," in Proc. IEEE Int. Conf. Systems, Man and Cybernetics (SMC), vol. 4, 2003, pp. 3816–3821.',
        '[16] H. Pan, X. Qi, M. Liu, and L. Liu, "Indoor scenario-based UWB anchor placement optimization method for indoor localization," Expert Syst. Appl., vol. 205, Art. no. 117723, 2022, doi: 10.1016/j.eswa.2022.117723.',
        '[17] M. Pant, R. Thangaraj, C. Grosan, and A. Abraham, "Hybrid differential evolution-particle swarm optimization algorithm for solving global optimization problems," in Proc. 3rd Int. Conf. Digital Information Management (ICDIM), 2008, pp. 18–24, doi: 10.1109/ICDIM.2008.4746766.',
        '[18] S. Wang, M. Gao, L. Li, D. Lv, and Y. Li, "UWB base station deployment optimization method considering NLOS effects based on Levy flight-improved particle swarm optimizer," Sensors, vol. 25, no. 6, Art. no. 1785, 2025, doi: 10.3390/s25061785.',
        '[19] K. S. Anusha, R. Ramanathan, and M. Jayakumar, "Device free localisation techniques in indoor environments," Defence Science Journal, vol. 69, no. 4, pp. 378–388, Jul. 2019, doi: 10.14429/dsj.69.13214.',
        '[20] D. Zhang, Z. Fang, L. Chen, H. Sun, and Y. Wang, "Research on an improved DV-HOP localization algorithm based on PSODE in WSN," J. Commun., vol. 10, no. 9, pp. 728–733, Sep. 2015, doi: 10.12720/jcm.10.9.728-733.',
        '[21] S. R. Sujatha and M. Siddappa, "Node localization method for wireless sensor networks based on hybrid optimization of particle swarm optimization and differential evolution," IOSR J. Comput. Eng., vol. 19, no. 2, pp. 7–12, Mar.–Apr. 2017, doi: 10.9790/0661-1902030712.',
        '[22] D. Han, Y. Yu, K.-C. Li, and R. F. de Mello, "Enhancing the sensor node localization algorithm based on improved DV-Hop and DE algorithms in wireless sensor networks," Sensors, vol. 20, no. 2, Art. no. 343, Jan. 2020, doi: 10.3390/s20020343.',
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.32)
        p.paragraph_format.first_line_indent = Inches(-0.32)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2.6)
        p.paragraph_format.line_spacing = 1.08
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(8.5)
        r.font.color.rgb = BLACK
        md.append(f"{ref}\n")

    # =========================================================================
    # CONTRIBUTORS (DSJ STYLE)
    # =========================================================================
    add_h1("CONTRIBUTORS")
    add_para(
        "Ms Ragini V S is pursuing her B.Tech in Computer and Communication Engineering at Amrita School of Engineering, "
        "Amrita Vishwa Vidyapeetham, Coimbatore, India. Her research interests include indoor localization systems, "
        "metaheuristic optimization, wireless sensing, applied machine learning, and cybersecurity engineering. "
        "In the current work, she designed the 3D simulation laboratory, formulated the research problem statement, "
        "executed the comparative benchmarks and public dataset validations, and prepared the manuscript.",
        size=9.1,
    )

    doc.save(str(OUT_DOCX))
    for dst in (DESKTOP_DOCX, DOWNLOADS_DOCX):
        for suffix in ("", "_v2", "_v3", "_Final"):
            cand = dst if not suffix else dst.with_name(dst.stem + suffix + dst.suffix)
            try:
                shutil.copy2(OUT_DOCX, cand)
                print(f"Copied to: {cand}")
                break
            except PermissionError:
                continue

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"Saved DOCX: {OUT_DOCX}")
    print(f"Saved MD:   {OUT_MD}")


if __name__ == "__main__":
    build_paper()
