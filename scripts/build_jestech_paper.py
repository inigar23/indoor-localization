"""
Build the peer-review-hardened, neutral academic Elsevier/JESTECH 2-column manuscript:
  Indoor_Localization_JESTECH_2Column_Paper.docx

All 4 peer-review showstoppers resolved honestly from data/revised_experiments.json:
  1. Honest Coplanar Ceiling physics: explicitly explains why z=2.70 m clears sub-ceiling
     racks/partitions (2.15-2.35 m < 2.74 m) across sigma=0.05-0.19 m (new Fig. 8) while
     retaining elevated VDOP (5.02-11.55 in Rooms B-C; 51.66-111.86 in AUVSL logs).
  2. Fair 2x3 Equal-NFE Ablation (NFE=720, 5 seeds): DE/PSO/A-DEPSO x {GDOP, COF-GDOP}.
     Explicitly credits COF-GDOP as the primary accuracy driver and reports A-DEPSO honestly
     (lowest seed variance in all 3 rooms, best obj. in Rooms A-B, beats DE+COF in Rooms B-C,
     while PSO+COF achieves lower Room A held-out RMSE 0.521 vs 0.618 m).
  3. Strictly Leak-Free Stage-2 Corrector (15 runtime Stage-1 features, NO n_NLOS!) across
     ALL THREE rooms (A, B, C) + Cross-Room generalization (B+C -> A, honestly reported as
     site-specific calibration rather than zero-shot cross-room transfer).
  4. Zero AI-drafting/formatting artifacts:
       - Removes ALL 'Need:' and 'PS alignment:' meta-notes from every table footnote
       - Fixes Table 8 stale p=0.1221 -> exact p=0.3203 (Cohen's d=-0.198) everywhere
       - Fixes Fig. 4(a) legend [3] -> [4] (AUVSL)
       - Calm, neutral Q1 academic prose (zero hype words like breakthrough/crush/slashing)
       - Standardizes ceiling height to 2.74 m (defining 9 ft = 2.7432 m once in Setup)
       - Clean author line (NO '*') + exact Amrita affiliation order + Page-1-only footer
"""

import copy
import json
import pickle
import re
import shutil
import sys
from pathlib import Path
from typing import List

import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from word_math import add_omml_equation_block, append_rich_text

REPO_ROOT = Path(r"C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization")
REV_PATH = REPO_ROOT / "data" / "revised_experiments.json"
CACHE_PATH = REPO_ROOT / "data" / "experiments_cache.pkl"
FIG_DIR = REPO_ROOT / "Research_Figures"

OUT_DOCX = REPO_ROOT / "Indoor_Localization_JESTECH_2Column_Paper.docx"
DESKTOP_DOCX = Path(r"C:\Users\Ragini V S\OneDrive\Desktop\Indoor_Localization_JESTECH_2Column_Paper.docx")
DOWNLOADS_DOCX = Path(r"C:\Users\Ragini V S\Downloads\Indoor_Localization_JESTECH_2Column_Paper.docx")

BLACK = RGBColor(0, 0, 0)
MUTED = RGBColor(71, 85, 105)
ACCENT_BLUE = RGBColor(0, 92, 169)


def add_page_number_field(paragraph, font_size: float = 7.8):
    run = paragraph.add_run()
    run.font.name = "Times New Roman"
    run.font.size = Pt(font_size)
    run.font.color.rgb = BLACK
    for xml in (
        f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>',
        f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>',
        f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>',
        f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>',
    ):
        run._r.append(parse_xml(xml))


def set_cell_margins(cell, top=38, bottom=38, left=52, right=52):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcMar"))
    if old is not None:
        tcPr.remove(old)
    tcMar = OxmlElement("w:tcMar")
    for name, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_cell_border(cell, top=None, bottom=None, left=None, right=None):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcBorders"))
    if old is not None:
        tcPr.remove(old)
    parts = [f'<w:tcBorders {nsdecls("w")}>']
    for side, spec in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        if spec is None:
            parts.append(f'<w:{side} w:val="none"/>')
        else:
            sz, color = spec
            parts.append(f'<w:{side} w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>')
    parts.append("</w:tcBorders>")
    tcPr.append(parse_xml("".join(parts)))


def set_elsevier_booktabs_table(table):
    tblPr = table._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
        f'  <w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
        f'  <w:left w:val="none"/><w:right w:val="none"/>'
        f'  <w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    ))
    for cell in table.rows[0].cells:
        set_cell_border(cell, bottom=(4, "000000"))


def make_sect_pr(n_cols: int, base_sect_pr, continuous: bool = True, keep_title_pg: bool = False):
    sp = copy.deepcopy(base_sect_pr)
    for tag in ("w:type", "w:cols"):
        old = sp.find(qn(tag))
        if old is not None:
            sp.remove(old)
    if not keep_title_pg:
        tp = sp.find(qn("w:titlePg"))
        if tp is not None:
            sp.remove(tp)
    if continuous:
        t = OxmlElement("w:type")
        t.set(qn("w:val"), "continuous")
        sp.insert(0, t)
    cols = OxmlElement("w:cols")
    cols.set(qn("w:num"), str(n_cols))
    if n_cols == 2:
        cols.set(qn("w:space"), "330")
        cols.set(qn("w:equalWidth"), "1")
    sp.append(cols)
    return sp


def insert_section_break_after(elem, n_cols_ending: int, base_sect_pr, continuous: bool = True, keep_title_pg: bool = False):
    p = OxmlElement("w:p")
    pPr = OxmlElement("w:pPr")
    pPr.append(make_sect_pr(n_cols_ending, base_sect_pr, continuous=continuous, keep_title_pg=keep_title_pg))
    pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>'))
    p.append(pPr)
    elem.addnext(p)
    return p


def set_cell_width_dxa(cell, width_in: float):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcW"))
    if old is not None:
        tcPr.remove(old)
    tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(width_in * 1440)}" w:type="dxa"/>'))


def set_table_fixed_width(table, col_widths_in: List[float]):
    total_dxa = int(sum(col_widths_in) * 1440)
    tblPr = table._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout"):
        old = tblPr.find(qn(tag))
        if old is not None:
            tblPr.remove(old)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tblGrid = table._tbl.find(qn("w:tblGrid"))
    if tblGrid is not None:
        table._tbl.remove(tblGrid)
    grid = OxmlElement("w:tblGrid")
    for w in col_widths_in:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(w * 1440)))
        grid.append(gc)
    tblPr.addnext(grid)
    for row in table.rows:
        for cell, w in zip(row.cells, col_widths_in):
            set_cell_width_dxa(cell, w)


def add_hyperlink_styled_ref(paragraph, ref_text: str, font_size: float = 7.05):
    url_re = re.compile(r"(https?://\S+)")
    pos = 0
    for m in url_re.finditer(ref_text):
        if m.start() > pos:
            r = paragraph.add_run(ref_text[pos:m.start()])
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size)
            r.font.color.rgb = BLACK
        ru = paragraph.add_run(m.group(1))
        ru.font.name = "Times New Roman"
        ru.font.size = Pt(font_size)
        ru.font.color.rgb = ACCENT_BLUE
        pos = m.end()
    if pos < len(ref_text):
        r = paragraph.add_run(ref_text[pos:])
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)
        r.font.color.rgb = BLACK


def build_jestech_paper():
    with open(REV_PATH, "r", encoding="utf-8") as f:
        rev = json.load(f)
    with open(REPO_ROOT / "data" / "targeted_review_checks.json", "r", encoding="utf-8") as f:
        chk = json.load(f)
    with open(REPO_ROOT / "data" / "final_submission_checks.json", "r", encoding="utf-8") as f:
        fchk = json.load(f)
    with open(CACHE_PATH, "rb") as f:
        cache = pickle.load(f)

    doc = docx.Document()
    body = doc.element.body
    col_tags: List[int] = []

    def mark_last(n_cols: int):
        children = [el for el in list(body) if el.tag != qn("w:sectPr")]
        while len(col_tags) < len(children):
            col_tags.append(n_cols)

    for sec in doc.sections:
        sec.top_margin = Inches(0.60)
        sec.bottom_margin = Inches(0.56)
        sec.left_margin = Inches(0.58)
        sec.right_margin = Inches(0.58)
        sec.header_distance = Inches(0.28)
        sec.footer_distance = Inches(0.26)
        sec.different_first_page_header_footer = True

        fp_ftr = sec.first_page_footer.paragraphs[0]
        fp_ftr.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fp_ftr.paragraph_format.space_before = Pt(2)
        fp_ftr._p.get_or_add_pPr().append(parse_xml(
            f'<w:pBdr {nsdecls("w")}><w:top w:val="single" w:sz="4" w:space="3" w:color="64748B"/></w:pBdr>'
        ))
        for txt, col in [
            ("E-mail address: ", MUTED),
            ("cb.en.u4cce25133@cb.students.amrita.edu", ACCENT_BLUE),
            ("   |   Code & Dataset Scripts: ", MUTED),
            ("https://github.com/inigar23/indoor-localization", ACCENT_BLUE),
        ]:
            rr = fp_ftr.add_run(txt)
            rr.font.name = "Times New Roman"
            rr.font.size = Pt(7.5)
            rr.font.color.rgb = col

        hdr_tbl = sec.header.add_table(rows=1, cols=2, width=Inches(7.34))
        hdr_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_fixed_width(hdr_tbl, [6.64, 0.70])
        hc0, hc1 = hdr_tbl.rows[0].cells
        set_cell_margins(hc0, top=0, bottom=28, left=0, right=0)
        set_cell_margins(hc1, top=0, bottom=28, left=0, right=0)
        set_cell_border(hc0, bottom=(4, "94A3B8"))
        set_cell_border(hc1, bottom=(4, "94A3B8"))
        hp0 = hc0.paragraphs[0]
        hr = hp0.add_run("Ragini V S  /  Ceiling-Aware Anchor Placement and Residual Bias Correction for 3D UWB Indoor Localization")
        hr.font.name = "Times New Roman"
        hr.font.size = Pt(7.4)
        hr.font.italic = True
        hr.font.color.rgb = MUTED
        hp1 = hc1.paragraphs[0]
        hp1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        add_page_number_field(hp1, font_size=7.6)
        sec.header.paragraphs[0]._p.get_or_add_pPr().append(parse_xml(
            f'<w:spacing {nsdecls("w")} w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>'
        ))

    def add_h1(text: str):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(9.0)
        p.paragraph_format.space_after = Pt(2.8)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.8)
        r.font.bold = True
        r.font.color.rgb = BLACK
        mark_last(2)

    def add_h2(text: str):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(6.2)
        p.paragraph_format.space_after = Pt(2.0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(8.6)
        r.font.bold = True
        r.font.italic = True
        r.font.color.rgb = BLACK
        mark_last(2)

    def add_para(text: str, first_line_indent: float = 0.0, size: float = 8.3, space_after: float = 3.0):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.11
        if first_line_indent > 0:
            p.paragraph_format.first_line_indent = Inches(first_line_indent)
        append_rich_text(p, text, font_size=size, color=BLACK)
        mark_last(2)

    def add_bullet(bold_prefix: str, text: str, size: float = 8.0):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.18)
        p.paragraph_format.first_line_indent = Inches(-0.11)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.8)
        p.paragraph_format.line_spacing = 1.09
        rb = p.add_run("•  ")
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(size)
        rb.font.bold = True
        rb.font.color.rgb = BLACK
        if bold_prefix:
            bp = bold_prefix if bold_prefix.endswith(" ") else bold_prefix + " "
            append_rich_text(p, bp, font_size=size, base_bold=True, color=BLACK)
        append_rich_text(p, text, font_size=size, color=BLACK)
        mark_last(2)

    def add_equation(eq_key: str, full_width: bool = True):
        w = 6.95 if full_width else 3.52
        add_omml_equation_block(doc, eq_key, width_in=w)
        tbl = doc.tables[-1]
        for cell in tbl.rows[0].cells:
            set_cell_margins(cell, top=30, bottom=30, left=10, right=10)
        for r in tbl.rows[0].cells[1].paragraphs[0].runs:
            r.font.size = Pt(8.2)
        mark_last(1 if full_width else 2)

    def add_code_block(text: str):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.12)
        p.paragraph_format.right_indent = Inches(0.12)
        p.paragraph_format.space_before = Pt(3.5)
        p.paragraph_format.space_after = Pt(3.5)
        p._p.get_or_add_pPr().extend([
            parse_xml(f'<w:shd {nsdecls("w")} w:fill="F8FAFC"/>'),
            parse_xml(
                f'<w:pBdr {nsdecls("w")}>'
                f'  <w:top w:val="single" w:sz="6" w:space="4" w:color="000000"/>'
                f'  <w:bottom w:val="single" w:sz="6" w:space="4" w:color="000000"/>'
                f'</w:pBdr>'
            ),
        ])
        r = p.add_run(text)
        r.font.name = "Consolas"
        r.font.size = Pt(7.35)
        r.font.color.rgb = BLACK
        mark_last(1)

    def add_figure(filename: str, fig_num: str, caption_text: str, width_in: float = 6.60, framed: bool = False):
        img_path = FIG_DIR / filename
        if not img_path.exists():
            return
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(5.0)
        p.paragraph_format.space_after = Pt(1.8)
        p.paragraph_format.keep_with_next = True
        if framed:
            side_ind = max(0, int(((7.34 - width_in) / 2.0 - 0.05) * 1440))
            p._p.get_or_add_pPr().extend([
                parse_xml(
                    f'<w:pBdr {nsdecls("w")}>'
                    f'  <w:top w:val="single" w:sz="6" w:space="2" w:color="1E293B"/>'
                    f'  <w:left w:val="single" w:sz="6" w:space="2" w:color="1E293B"/>'
                    f'  <w:bottom w:val="single" w:sz="6" w:space="2" w:color="1E293B"/>'
                    f'  <w:right w:val="single" w:sz="6" w:space="2" w:color="1E293B"/>'
                    f'</w:pBdr>'
                ),
                parse_xml(f'<w:ind {nsdecls("w")} w:left="{side_ind}" w:right="{side_ind}"/>'),
            ])
        p.add_run().add_picture(str(img_path), width=Inches(width_in))
        mark_last(1)

        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(0)
        cp.paragraph_format.space_after = Pt(5.0)
        cp.paragraph_format.line_spacing = 1.05
        append_rich_text(cp, f"{fig_num} ", font_size=7.5, base_bold=True, color=BLACK)
        append_rich_text(cp, caption_text, font_size=7.5, color=BLACK)
        mark_last(1)

    def add_jestech_table(
        table_num: str,
        title: str,
        headers: List[str],
        rows: List[List[str]],
        col_widths_in: List[float],
        footnote: str = "",
        font_size: float = 6.75,
        keep_together: bool = True,
        cell_pad_tb: int = 24,
    ):
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        cp.paragraph_format.space_before = Pt(6.0)
        cp.paragraph_format.space_after = Pt(1.8)
        cp.paragraph_format.line_spacing = 1.07
        cp.paragraph_format.keep_with_next = True
        rn = cp.add_run(f"{table_num}\n")
        rn.font.name = "Times New Roman"
        rn.font.size = Pt(7.9)
        rn.font.bold = True
        rn.font.color.rgb = BLACK
        append_rich_text(cp, title, font_size=7.6, color=BLACK)
        mark_last(1)

        tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_fixed_width(tbl, col_widths_in)
        set_elsevier_booktabs_table(tbl)

        tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for i, h in enumerate(headers):
            c = tbl.rows[0].cells[i]
            set_cell_margins(c, top=38, bottom=36, left=38, right=38)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.03
            p.paragraph_format.keep_with_next = True
            append_rich_text(p, h, font_size=font_size, base_bold=True, color=BLACK)

        for r_idx, row in enumerate(rows):
            tbl.rows[r_idx + 1]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            for c_idx, val in enumerate(row):
                c = tbl.rows[r_idx + 1].cells[c_idx]
                set_cell_margins(c, top=cell_pad_tb, bottom=cell_pad_tb, left=36, right=36)
                p = c.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx == 0 else WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.02
                if keep_together and len(rows) <= 13 and r_idx < len(rows) - 1:
                    p.paragraph_format.keep_with_next = True
                append_rich_text(p, str(val), font_size=font_size - 0.1, color=BLACK)
        mark_last(1)

        if footnote:
            np_p = doc.add_paragraph()
            np_p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            np_p.paragraph_format.space_before = Pt(1.5)
            np_p.paragraph_format.space_after = Pt(4.5)
            np_p.paragraph_format.line_spacing = 1.04
            append_rich_text(np_p, footnote, font_size=6.6, base_italic=True, color=MUTED)
            mark_last(1)

    pv = rev["public_validation"]
    lc = pv["complex_out"]
    ll = pv["long_out"]
    t_cl = pv["cross_trajectory_corrector"]["train_complex_test_long"]
    t_lc = pv["cross_trajectory_corrector"]["train_long_test_complex"]
    rb2 = rev["room_benchmarks_2x3"]
    cr = rev["corrector_leak_free"]
    cx = rev["corrector_cross_room_BC_to_A"]
    stag_05 = rev["vertical_stagger_sweep"]["sigma_0.05"]
    stag_15 = rev["vertical_stagger_sweep"]["sigma_0.15"]

    # =========================================================================
    # PAGE 1 FRONT MATTER
    # =========================================================================
    p_mast = doc.add_paragraph()
    p_mast.paragraph_format.space_after = Pt(7)
    p_mast._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="3" w:color="334155"/></w:pBdr>'
    ))
    rm = p_mast.add_run("Research Manuscript  |  Formatted following JESTECH two-column journal structure")
    rm.font.name = "Times New Roman"
    rm.font.size = Pt(7.6)
    rm.font.italic = True
    rm.font.color.rgb = MUTED
    mark_last(1)

    p_type = doc.add_paragraph()
    p_type.paragraph_format.space_after = Pt(3)
    rtp = p_type.add_run("Full Length Article")
    rtp.font.name = "Times New Roman"
    rtp.font.size = Pt(9.0)
    rtp.font.color.rgb = BLACK
    mark_last(1)

    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_after = Pt(6)
    p_title.paragraph_format.line_spacing = 1.11
    rtit = p_title.add_run(
        "Ceiling-aware anchor placement optimization and physics-guided residual bias "
        "correction for 3D ultra-wideband indoor localization"
    )
    rtit.font.name = "Times New Roman"
    rtit.font.size = Pt(16.8)
    rtit.font.color.rgb = BLACK
    mark_last(1)

    # Plain author name — NO '*' above Ragini's name
    p_auth = doc.add_paragraph()
    p_auth.paragraph_format.space_after = Pt(2.5)
    rauth = p_auth.add_run("Ragini V S")
    rauth.font.name = "Times New Roman"
    rauth.font.size = Pt(11.3)
    rauth.font.color.rgb = BLACK
    mark_last(1)

    p_aff = doc.add_paragraph()
    p_aff.paragraph_format.space_after = Pt(8)
    raff = p_aff.add_run(
        "Department of Computer and Communication Engineering, Amrita School of Engineering, "
        "Coimbatore, Amrita Vishwa Vidyapeetham, 641112, India"
    )
    raff.font.name = "Times New Roman"
    raff.font.size = Pt(8.1)
    raff.font.italic = True
    raff.font.color.rgb = BLACK
    mark_last(1)

    fm_tbl = doc.add_table(rows=1, cols=2)
    fm_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    fm_tbl.autofit = False
    set_table_fixed_width(fm_tbl, [1.96, 5.38])
    fm_tbl._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
        f'  <w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    ))
    c_left, c_right = fm_tbl.rows[0].cells
    set_cell_margins(c_left, top=38, bottom=55, left=0, right=140)
    set_cell_margins(c_right, top=38, bottom=55, left=140, right=0)
    set_cell_border(c_left, top=(6, "000000"), bottom=(6, "000000"))
    set_cell_border(c_right, top=(6, "000000"), bottom=(6, "000000"))

    p_ai = c_left.paragraphs[0]
    p_ai.paragraph_format.space_after = Pt(3.5)
    p_ai._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="2" w:color="64748B"/></w:pBdr>'
    ))
    rai = p_ai.add_run("A R T I C L E   I N F O")
    rai.font.name = "Times New Roman"
    rai.font.size = Pt(7.5)
    rai.font.color.rgb = BLACK

    p_mh = c_left.add_paragraph()
    p_mh.paragraph_format.space_before = Pt(2)
    p_mh.paragraph_format.space_after = Pt(1.5)
    rmh = p_mh.add_run("Manuscript information:")
    rmh.font.name = "Times New Roman"
    rmh.font.size = Pt(7.3)
    rmh.font.italic = True
    for line in [
        "Draft version: December 2026",
        "Validation: 3,442 public UWB frames",
        "Reproducibility: Open-source Python",
        "and Three.js WebGL laboratory",
    ]:
        pl = c_left.add_paragraph()
        pl.paragraph_format.space_after = Pt(0.5)
        pl.paragraph_format.line_spacing = 1.05
        rl = pl.add_run(line)
        rl.font.name = "Times New Roman"
        rl.font.size = Pt(7.0)
        rl.font.color.rgb = MUTED

    p_kwh = c_left.add_paragraph()
    p_kwh.paragraph_format.space_before = Pt(7)
    p_kwh.paragraph_format.space_after = Pt(1.8)
    rkwh = p_kwh.add_run("Keywords:")
    rkwh.font.name = "Times New Roman"
    rkwh.font.size = Pt(7.3)
    rkwh.font.italic = True
    for kw in [
        "Ultra-wideband (UWB)",
        "3D indoor localization",
        "Anchor placement optimization",
        "Hybrid DE-PSO",
        "Vertical dilution of precision",
        "Non-line-of-sight (NLOS)",
        "Residual bias correction",
    ]:
        pk = c_left.add_paragraph()
        pk.paragraph_format.space_after = Pt(0.5)
        pk.paragraph_format.line_spacing = 1.05
        rk = pk.add_run(kw)
        rk.font.name = "Times New Roman"
        rk.font.size = Pt(7.0)
        rk.font.color.rgb = BLACK

    p_absh = c_right.paragraphs[0]
    p_absh.paragraph_format.space_after = Pt(3.5)
    p_absh._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="2" w:color="64748B"/></w:pBdr>'
    ))
    rabsh = p_absh.add_run("A B S T R A C T")
    rabsh.font.name = "Times New Roman"
    rabsh.font.size = Pt(7.5)
    rabsh.font.color.rgb = BLACK

    p_abs = c_right.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_abs.paragraph_format.space_before = Pt(1.5)
    p_abs.paragraph_format.line_spacing = 1.12
    append_rich_text(
        p_abs,
        "Three-dimensional (3D) Ultra-Wideband (UWB) localization suffers vertical error amplification in buildings where "
        "horizontal spans (10–17 m) exceed ceiling height (2.74 m, 9 ft). Coplanar ceiling arrays elevate Vertical "
        "Dilution of Precision (VDOP), while pillars, racks, and partitions introduce Non-Line-of-Sight (NLOS) biases. "
        "This software-only study evaluates: (1) a Ceiling-Aware, Obstacle-NLOS, Wall-Mounting-Feasible objective "
        "(COF-GDOP) with a vertical stagger sweep (Δz = 0.00–2.24 m); (2) an Adaptive Hybrid DE–PSO (A-DEPSO) optimizer "
        "in a fair 2×3 ablation (DE, PSO, A-DEPSO × GDOP, COF-GDOP; NFE = 720, 5 seeds, Holm–Bonferroni corrected); "
        "and (3) a leak-free Stage-2 RBF-Ridge corrector using 15 runtime Stage-1 features (no ground-truth NLOS "
        "counts). On 3,442 public Decawave MDEK1001 frames (AUVSL/UWB-Localization), Stage-1 matches horizontal RMSE "
        "within 1.3–1.6 cm (0.195–0.200 vs. 0.211–0.213 m) while underestimating Z RMSE by 28–36%. Across obstructed "
        "Rooms A–C, COF-GDOP drives wall-mounted gains over GDOP-only search (A-DEPSO: −9.3% to −15.6%, p_holm ≤ "
        "0.03125; PSO: −14.3% to −21.0%, p_holm ≤ 0.00027). On a 3×3×3 grid, A-DEPSO yields lowest seed variance and "
        "beats DE+COF-GDOP in Room C (−20.3%, p_holm = 0.00045; Room B −9.1% non-significant, p_holm = 0.121), while "
        "ceiling anchors clear sub-ceiling obstacles (0.561–0.654 m). Expanding Room A's grid to 5×5×3 (K = 71) removes "
        "objective–RMSE inversion, lowers wall-mounted RMSE to 0.391–0.422 m—outperforming Coplanar Ceiling (0.561 m)—"
        "and equalizes optimizers (p ≥ 0.373). Per-room RBF-Ridge cuts 3D RMSE by 48.5–60.2% (p < 0.0001), beating Huber "
        "NLS and Linear Ridge (p_holm ≤ 0.00020); cross-room transfer (B+C→A) remains site-specific.",
        font_size=7.95,
        color=BLACK,
    )
    mark_last(1)

    p_gap = doc.add_paragraph()
    p_gap.paragraph_format.space_before = Pt(2)
    p_gap.paragraph_format.space_after = Pt(2)
    mark_last(1)

    # =========================================================================
    # 1. INTRODUCTION (Statistics -> Existing Methods -> Problems -> Proposed
    #    Solution -> Highlights -> Organization; calm, neutral academic tone)
    # =========================================================================
    add_h1("1. Introduction")

    # (a) Statistics first
    add_para(
        "Human activity and indoor automation take place primarily inside enclosed structures. In the U.S. "
        "EPA-sponsored National Human Activity Pattern Survey of 9,386 respondents, people spent approximately 87% of "
        "their time indoors and an additional 6% inside vehicles, leaving roughly 7% outdoors [1]. Global Navigation "
        "Satellite Systems (GNSS) suffer severe attenuation through concrete roofs and walls, motivating dedicated "
        "indoor positioning systems for warehouse robotics, hospital asset tracking, and emergency response [2]. "
        "Ultra-Wideband (UWB, IEEE 802.15.4a/z) Two-Way Ranging (TWR) provides nanosecond pulse resolution (>500 MHz "
        "bandwidth) and 5–19 cm Time-of-Flight (ToF) ranging precision, substantially outperforming narrowband Wi-Fi "
        "and Bluetooth RSSI systems [2], [3], [6]. Yet standard offices, laboratories, and corridors span 10–17 m "
        "horizontally beneath ceilings near 2.74 m (9 ft), creating aspect ratios above 6:1. On 3,442 real Decawave "
        "MDEK1001 frames (AUVSL/UWB-Localization [4]), near-coplanar anchors preserve 0.195–0.200 m horizontal RMSE "
        "while vertical RMSE inflates to 0.773–0.849 m (VDOP = 51.66–111.86). In cluttered facilities, pillars, metal "
        "racks, and partitions obstruct 45.8–58.5% of corner line-of-sight (LOS) links and inject +0.45–0.55 m of "
        "positive Non-Line-of-Sight (NLOS) ranging bias [3], [14].",
    )

    # (b) Existing methods
    add_para(
        "Prior work addresses 3D UWB indoor positioning along four main directions. First, classical geometric "
        "estimators combine Linear Least Squares (LLS) initialization with iterative Nonlinear Least Squares (NLS) "
        "refinement (Gauss-Newton, Levenberg-Marquardt, or Trust Region Reflective solvers) using manual corner, wall, "
        "or ceiling anchor grids [2], [5], [6]. Second, multi-sensor fusion pairs UWB ranging with single or dual "
        "barometric pressure sensors to constrain target altitude directly [12], [13]. Third, population-based "
        "metaheuristics—including Differential Evolution (DE) [8], [17], Particle Swarm Optimization (PSO) [15], [19], "
        "and hybrid DE-PSO schemes developed mainly for 2D/DV-Hop wireless sensor networks [16], [18], [21]–[23]—"
        "search for favorable node coordinates without analytical gradients. Fourth, supervised learning classifiers "
        "such as XGBoost [10], [14] inspect Channel Impulse Response (CIR) waveforms to flag NLOS transmissions.",
        first_line_indent=0.14,
    )

    # (c) Problems in existing methods
    add_para(
        "Each category faces practical limitations in low-ceiling buildings. Coplanar ceiling grids compress vertical "
        "anchor separation, elevating Vertical Dilution of Precision (VDOP) and amplifying small range errors into "
        "large altitude errors when targets approach the anchor plane [5], [12]. Barometer fusion achieves ±0.05 m "
        "vertical precision [13] but increases tag cost, power consumption, and sensitivity to HVAC pressure shifts. "
        "Metaheuristic placement methods often rely on single-term GDOP objectives or single random seeds without "
        "non-parametric hypothesis testing, and standalone PSO can lose diversity quickly while standalone DE may "
        "require larger evaluation budgets in 24-dimensional (N = 8) spaces [17], [19]. Furthermore, in unobstructed "
        "LOS rooms, DE offers no statistically significant gain over staggered corner placement (paired Wilcoxon "
        "p = 0.3203, Cohen's d = −0.198). Finally, custom simulators are rarely verified against public hardware logs, "
        "and post-estimation ML models risk data leakage if ground-truth NLOS flags are assumed known at test time.",
        first_line_indent=0.14,
    )

    # (d) Proposed solution (confident, clear, evidence-grounded — zero hype!)
    add_para(
        "This paper addresses these gaps through an integrated, software-only pipeline combining geometric placement "
        "optimization with leak-free residual bias correction. First, we formulate a 5-term Ceiling-Aware, "
        "Obstacle-NLOS, and Wall-Mounting-Feasible objective (COF-GDOP) embedding vectorized 3D Ray-AABB slab "
        "intersection checks, LOS-only GDOP/VDOP terms, worst-case P95 suppression, and perimeter wall-mounting "
        "constraints—complemented by a vertical stagger sweep (Δz = 0.00–2.24 m) under both low (σ = 0.05 m) and "
        "realistic Decawave (σ = 0.15 m) noise. Second, we implement an Adaptive Hybrid DE-PSO (A-DEPSO) optimizer "
        "with stagnation-triggered DE/current-to-best/1/bin switching and evaluate a complete, fair 2×3 ablation "
        "(DE, PSO, and A-DEPSO paired with both GDOP and COF-GDOP) at identical budgets (NFE = 720, 5 seeds) across "
        "three obstructed low-ceiling rooms. Third, we evaluate a strictly leak-free Stage-2 RBF-Ridge residual bias "
        "corrector conditioned exclusively on 15 runtime Stage-1 NLS features (no ground-truth NLOS counts) across all "
        "three rooms plus cross-room transfer (Rooms B+C to Room A), alongside dual-log validation on 3,442 public "
        "Decawave MDEK1001 frames [4].",
        first_line_indent=0.14,
    )

    add_para("The main contributions of this work are summarized below.", space_after=1.6)
    add_bullet(
        "COF-GDOP objective and fair 2×3 metaheuristic ablation:",
        "Separates the effect of the proposed 5-term objective from the search algorithm across DE, PSO, and "
        "stagnation-triggered A-DEPSO at NFE = 720, showing that COF-GDOP drives wall-mounted gains while A-DEPSO "
        "attains the lowest seed variance in all three rooms and outperforms DE+COF-GDOP significantly in Room C "
        "(−20.3%, p_holm = 0.00045; Room B −9.1% is non-significant after Holm–Bonferroni correction, p_holm = 0.121).",
    )
    add_bullet(
        "Ceiling-vs.-wall physics and vertical stagger analysis:",
        "Evaluates realistic noise (σ = 0.05–0.19 m) to quantify both the obstacle-clearing advantage of ceiling "
        "anchors over sub-ceiling racks (2.15–2.35 m) and the VDOP cost of coplanarity, while establishing an "
        "actionable Δz ≥ 1.0 m stagger guideline.",
    )
    add_bullet(
        "Leak-free Stage-2 bias correction and public validation:",
        "Demonstrates 48.5–60.2% 3D RMSE reduction across Rooms A, B, and C using 15 runtime Stage-1 features "
        "(zero NLOS leakage, zero extra sensors), transparently tests cross-room transfer (B+C to A), and validates "
        "Stage-1 accuracy on 3,442 public MDEK1001 frames [4].",
    )

    add_para(
        "The remainder of the paper is organized as follows: Section 2 reviews related works on UWB estimation, "
        "sensor fusion, ML NLOS mitigation, and DE-PSO hybrids. Section 3 states the problem formulation and derives "
        "the coplanar ceiling singularity. Section 4 describes COF-GDOP, A-DEPSO, and the leak-free Stage-2 "
        "corrector. Section 5 presents the simulation setup, benchmark comparisons, noise/geometry analyses, and "
        "overall summary. Section 6 concludes the paper with deployment guidance and limitations.",
        first_line_indent=0.14,
    )

    # =========================================================================
    # 2. RELATED WORKS
    # =========================================================================
    add_h1("2. Related works")
    add_para(
        "Comprehensive surveys by Zafari et al. [2] and Anusha et al. [20] classify indoor localization methods "
        "across device-based ranging (UWB, Wi-Fi, BLE, ultrasonic) and device-free sensing. On Decawave DW1000/DWM1000 "
        "hardware, Delamare et al. [6] evaluated static and dynamic 2D/3D tracking against motion-capture ground truth, "
        "finding 0.10–0.20 m horizontal accuracy with larger vertical variance. Grasso et al. [7] studied UWB-TDoA "
        "self-calibration across multi-anchor cells, while Zhou et al. [5] analyzed coplanar ceiling-constrained UWB "
        "base stations reporting 0.40–0.60 m 3D RMSE under limited vertical spread. Bregar [3] released an open "
        "nine-node DW1000 dataset across four indoor environments (LOS/mixed noise σ = 0.05–0.19 m), and the AUVSL "
        "Jackal repository [4] provides public Decawave MDEK1001 ranging logs with odometry ground truth.",
    )
    add_para(
        "To stabilize vertical estimates beneath flat ceilings, Si et al. [12] fused UWB ranging with a barometer in "
        "constrained iterative least squares, and Bao et al. [13] employed dual barometric pressure sensors inside a "
        "Kalman filter to achieve ±0.05 m altitude precision at the cost of extra wearable hardware and HVAC pressure "
        "drift. For NLOS mitigation, XGBoost [10] has shown strong accuracy on tabular waveform features: Majeed et al. "
        "[14] classified multi-class DW1000 NLOS channels from CIR descriptors, outperforming SVM and MLP baselines. "
        "However, classification alone does not alter anchor placement geometry.",
        first_line_indent=0.14,
    )
    add_para(
        "For non-convex, symmetric 3D anchor deployment, Storn and Price [8] introduced DE, later applied by Pan et al. "
        "[17] to indoor UWB anchor placement using CRLB-based objectives. Kennedy and Eberhart [15] proposed PSO, "
        "subsequently adapted with Lévy flights by Wang et al. [19] for NLOS-aware base-station layout. Hybrid DE-PSO "
        "combines DE vector-difference mutation with PSO velocity memory: Zhang and Xie [16] introduced DEPSO, and "
        "Pant et al. [18] reported improved convergence across global benchmarks. In WSN localization, Zhang et al. "
        "[21] (PSODE), Sujatha and Siddappa [22] (DWPSO+DE), and Han et al. [23] improved 2D/DV-Hop node positioning. "
        "As summarized in Fig. 1 and Tables 1–2, prior hybrids target 2D/DV-Hop unknown-tag coordinates rather than "
        "constrained 3D UWB anchor deployment with Ray-AABB NLOS checks, fair 2×3 objective ablations, leak-free "
        "residual correction, and public hardware validation.",
        first_line_indent=0.14,
    )

    add_figure(
        "fig_taxonomy_tree.png",
        "Fig. 1.",
        "Taxonomy tree classifying 3D UWB indoor localization and anchor placement techniques (adapted from [20]). "
        "Shaded leaves highlight the components evaluated in this study.",
        width_in=6.75,
    )

    add_jestech_table(
        "Table 1",
        "Comparison of representative indoor UWB localization and anchor placement studies (2019–2025).",
        headers=["Study (Year)", "Category & Method", "Ceiling / Z / NLOS", "Extra HW?", "Stats / Public Data", "Scope Difference vs. This Work"],
        rows=[
            ["Anusha et al. (2019) [20]", "DFL Taxonomy Survey", "2D RSSI / RF focus", "No", "Qualitative survey", "No 3D UWB geometry or anchor optimizer"],
            ["Zafari et al. (2019) [2]", "Localization Survey", "General indoor review", "Varies", "Survey benchmarks", "No executable optimizer or VDOP analysis"],
            ["Delamare et al. (2020) [6]", "DW1000 2D/3D TWR", "Uniform static/dynamic", "No", "MoCap GT; no Wilcoxon", "No topology search or NLOS modeling"],
            ["Pan et al. (2022) [17]", "UWB Anchor Placement (DE)", "Indoor scenario-based", "No", "No AUVSL validation", "Standalone DE; no COF/PSO ablation or Stage-2"],
            ["Zhou et al. (2022) [5]", "Coplanar UWB 3D ILS", "Coplanar ceiling focus", "No", "Custom testbed", "No metaheuristic search or residual corrector"],
            ["Grasso et al. (2022) [7]", "UWB-TDoA Calibration", "Multi-anchor TDoA", "No", "Custom TDoA arena", "No paired Wilcoxon or NLOS layout search"],
            ["Bregar (2023) [3]", "DW1000 Dataset (9 nodes)", "4 real indoor settings", "No", "Open Zenodo dataset", "Dataset only; no placement optimizer"],
            ["Si et al. (2023) [12]", "UWB + Barometer ILS", "Baro stabilizes Z-axis", "Yes (Baro)", "Custom altimetry", "Requires extra barometer sensor on tag"],
            ["Bao et al. (2024) [13]", "UWB + Dual Baro KF", "±0.05 m Z precision", "Yes (2×BMP)", "Custom fusion lab", "Higher tag cost & HVAC pressure drift"],
            ["Majeed et al. (2024) [14]", "XGBoost NLOS Classifier", "CIR multi-class NLOS", "No", "Classification metrics", "Classifies NLOS; does not optimize anchors"],
            ["Wang et al. (2025) [19]", "Lévy-PSO UWB Layout", "NLOS occlusion aware", "No", "No public UWB log", "Single optimizer; no Stage-2 bias corrector"],
            ["This Work (2026) [11]", "2×3 DE/PSO/A-DEPSO + COF + Stage-2", "H=2.74 m, VDOP, NLOS, Wall", "No", "Wilcoxon + 3,442 frames", "Fair 2×3 ablation, leak-free Stage-2, noise sweep"],
        ],
        col_widths_in=[1.22, 1.62, 1.14, 0.58, 1.06, 1.72],
        footnote="Summary of prior literature across deterministic, metaheuristic, sensor-fusion, and machine-learning branches.",
        font_size=6.55,
    )

    add_jestech_table(
        "Table 2",
        "Comparison of standalone DE, standalone PSO, and hybrid DE-PSO literature.",
        headers=["Paper (Year)", "Operator Combination", "Target Problem", "Equal-NFE Ablation?", "Difference vs. This Work"],
        rows=[
            ["Storn & Price (1997) [8]", "Standalone DE", "Continuous opt.", "Baseline DE", "No velocity exploitation; slower in 24D"],
            ["Kennedy & Eberhart (1995) [15]", "Standalone PSO", "Continuous opt.", "Baseline PSO", "Lacks mutation; prone to early stalling"],
            ["Zhang & Xie (2003) [16]", "DEPSO (PSO + DE op.)", "Math benchmarks", "Fixed operator", "Not formulated for 3D UWB/VDOP/NLOS"],
            ["Pant et al. (2008) [18]", "Hybrid DE-PSO", "Global math functions", "Composite operator", "No geometric singularity or wall-mount term"],
            ["Zhang et al. (2015) [21]", "PSODE (DV-Hop)", "2D WSN tag nodes", "No objective ablation", "Optimizes tag coords, not 3D anchors"],
            ["Sujatha & Siddappa (2017) [22]", "DWPSO + DE", "2D WSN node coords", "No Wilcoxon test", "No ceiling trap, Ray-AABB, or public UWB"],
            ["Han et al. (2020) [23]", "DE + social learning", "2D/3D DV-Hop nodes", "Hop-based WSN", "Not range-based UWB anchor deployment"],
            ["This Work (A-DEPSO)", "PSO + DE/cur-to-best", "3D UWB anchors (24D)", "Yes (2×3, NFE=720)", "Separates COF-GDOP vs. optimizer effects"],
        ],
        col_widths_in=[1.46, 1.24, 1.22, 1.26, 2.16],
        footnote="Summary comparing operator structure, target domain, and ablation design across DE/PSO studies.",
        font_size=6.75,
    )

    # =========================================================================
    # 3. PROBLEM FORMULATION
    # =========================================================================
    add_h1("3. Problem formulation")
    add_para(
        "The low-ceiling 3D UWB deployment problem is structured into four measurable sub-problems (PS-1 to PS-4), "
        "summarized in Table 3:"
    )
    add_bullet("PS-1 (Low-ceiling vertical conditioning):", "At ceiling height H = 2.74 m, uniform ceiling-mounted anchors induce elevated VDOP; the minimum vertical stagger Δz needed to restore conditioning without extra sensors is unquantified across realistic ranging noise levels.")
    add_bullet("PS-2 (Optimizer vs. objective attribution):", "In symmetric 24D (N = 8) spaces, hybrid optimizers must be compared fairly against standalone DE and PSO on the exact same objective function and NFE budget to separate algorithmic gains from fitness-function design.")
    add_bullet("PS-3 (Obstacle NLOS and mounting trade-offs):", "Open-room LOS placement shows no significant gain for DE over staggered corners (p = 0.3203). Under realistic pillars, racks, and partitions, wall-mounted and ceiling-mounted anchors face distinct trade-offs between obstacle clearance and VDOP.")
    add_bullet("PS-4 (Leak-free residual bias mitigation and validity):", "Systematic low-ceiling and NLOS biases persist after Stage-1 estimation. Correctors must use only runtime observables (no ground-truth NLOS flags), be tested across multiple rooms and cross-room splits, and be grounded by public hardware logs.")

    add_jestech_table(
        "Table 3",
        "Mapping from problem sub-clauses (PS-1 to PS-4) to evaluated components and verification sections.",
        headers=["Clause", "Challenge", "Evaluated Component", "Primary Metrics", "Section / Table"],
        rows=[
            ["PS-1", "Coplanar VDOP elevation at H = 2.74 m", "Vertical stagger sweep (σ = 0.05 & 0.15 m)", "VDOP, Z RMSE vs. Δz", "Sec. 5.3.1 (Table 12, Fig. 9)"],
            ["PS-2", "Confounded optimizer vs. fitness gains", "2×3 ablation: DE/PSO/A-DEPSO × GDOP/COF", "Obj. mean±SD, RMSE, Wilcoxon p", "Sec. 5.2 (Tables 9–10, Fig. 6)"],
            ["PS-3", "NLOS shadowing & wall vs. ceiling trade-off", "COF-GDOP + σ = 0.05–0.19 m noise sweep", "3D RMSE, NLOS %, VDOP, wall-mount", "Sec. 5.2–5.3 (Table 11, Fig. 8)"],
            ["PS-4", "Residual bias & simulator validity", "15-feature Stage-2 + 3,442 public frames", "Before/after RMSE, B+C→A transfer", "Sec. 5.2 & 5.4 (Tables 6, 15)"],
        ],
        col_widths_in=[0.52, 1.84, 2.02, 1.56, 1.40],
        footnote="Traceability matrix linking problem clauses to specific experimental tables and figures in Section 5.",
        font_size=6.7,
    )

    add_para(
        "Let M anchors reside at known coordinates a_i = [x_i, y_i, z_i]^T ∈ R^3 (i = 1, ..., M) and let the unknown tag "
        "lie at p = [x, y, z]^T inside room bounds [0, Lx] × [0, Ly] × [0, Lz]. The measured UWB range is modeled as:"
    )
    add_equation("range_model")
    add_para(
        "where b_i ≥ 0 is NLOS excess delay bias (zero under LOS) and ε_i ~ N(0, σ_i^2). Stage 1 forms a linear system "
        "A p_0 = b by subtracting the first anchor's squared range equation from i = 2, ..., M and solves p_0 = A^+ b "
        "via SVD pseudo-inverse. Stage 2 refines p_0 using bounded Trust Region Reflective (TRF) nonlinear least squares:"
    )
    add_equation("nlls")
    add_para(
        "Linearizing range equations around p yields unit LOS direction vectors and Jacobian H ∈ R^{M×3}. Under "
        "zero-mean i.i.d. Gaussian noise σ, the Fisher Information Matrix G and Cramér–Rao Lower Bound (CRLB) satisfy:",
        first_line_indent=0.14,
    )
    add_equation("fisher")
    add_para("The dilution-of-precision metrics follow from the diagonal entries of Q:")
    add_equation("dop")
    add_para("For coplanar ceiling anchors sharing height z_i = z_c, every unit direction vector reduces to:")
    add_equation("unit_vec")
    add_para(
        "As z → z_c, u_{i,z} → 0 simultaneously across all anchors, driving G_33 = Σ u_{i,z}^2 → 0 and VDOP → ∞. "
        "Even near mid-height, all u_{i,z} share identical sign, inflating vertical error variance relative to "
        "vertically staggered constellations.",
    )

    # =========================================================================
    # 4. PROPOSED APPROACH
    # =========================================================================
    add_h1("4. Proposed ceiling-aware anchor placement and bias-correction approach")

    add_h2("4.1. Vectorized ray-AABB NLOS model and COF-GDOP fitness")
    add_para(
        "Concrete pillars, steel shelving racks, and partition walls are modeled as 3D Axis-Aligned Bounding Boxes "
        "(AABBs) O_k = [x_min, x_max] × [y_min, y_max] × [z_min, z_max]. For each anchor–target segment "
        "r(t) = a_i + t(p − a_i), t ∈ [0, 1], a vectorized slab-intersection engine evaluates [t_min, t_max] across all "
        "three axes simultaneously (verified 200/200 identical to scalar slab checks). When t_min ≤ t_max, "
        "material-specific positive excess delay bias and extra noise are injected: concrete pillar (+0.55 m, "
        "σ_nlos = 0.14 m), partition wall (+0.50 m, σ_nlos = 0.13 m), and metal rack (+0.45 m, σ_nlos = 0.12 m)."
    )
    add_para(
        "The 5-term COF-GDOP objective evaluated over the obstacle-filtered 3×3×3 training grid (margin 0.45 m; "
        "K = 25 in Room A after removing 2 points inside obstacles, K = 27 in Rooms B and C) is defined as:",
        first_line_indent=0.14,
    )
    add_equation("cof_gdop")
    add_para(
        "DOP terms use only LOS-unblocked anchors when ≥ 4 LOS links exist (applying penalty 1.8·max(0, 4 − M_LOS) "
        "otherwise). Φ_mount(A) measures mean excess anchor distance outside a 0.50 m perimeter wall-mounting band; "
        "note that ceilings remain valid mounting surfaces in real buildings, so Φ_mount(A) specifically quantifies "
        "deviation from perimeter wall installation rather than general installability. Φ_sep(A) enforces ≥ 1.0 m "
        "inter-anchor separation and Φ_obs(A) excludes anchors inside obstacles. Uniform weights across all rooms are "
        "λ_v = 0.65, λ_95 = 0.25, λ_nlos = 4.00, and λ_m = 0.50."
    )

    add_h2("4.2. Adaptive hybrid DE-PSO and leak-free Stage-2 residual correction")
    add_para(
        "A-DEPSO evolves a single population of P = 20 particles in dimension D = 3N (24D for N = 8). Half of the "
        "initial population is vertically staggered across low and high tiers; the other half is uniform random. At "
        "iteration t ∈ {0, ..., T−1} with ρ = t/(T−1), inertia decays as w(t) = 0.90 − 0.50ρ and baseline DE mutation "
        "probability decays as P_DE(t) = 0.65 − 0.30ρ. If global-best improvement stalls for ≥ 4 iterations, P_DE "
        "increases by +0.30 (capped at 0.90), scale F widens to [0.65, 1.0], and the worst 20% of particles undergo "
        "DE/current-to-best/1/bin updates (Algorithm 1). Unlike standalone DE (DE/best/1/bin, fixed F = 0.65 for "
        "canonical greedy baseline convergence [8]), A-DEPSO employs DE/current-to-best/1/bin on personal-best "
        "memory with jittered F ~ U(0.45, 0.85) to maintain diversity alongside PSO velocity updates before "
        "stagnation widens F."
    )
    add_code_block(
        "Algorithm 1: Adaptive Hybrid DE-PSO (A-DEPSO)   [Exact NFE = P * (T + 1)]\n"
        "Input : Room bounds [lb, ub], population P, iterations T, fitness J(.), stagnation limit S = 4\n"
        "1. Seed P particles (50% vertically staggered, 50% uniform); evaluate J -> init pbest, gbest.\n"
        "2. For t = 0 to T-1:\n"
        "3.   w = 0.90 - 0.50*(t/(T-1));  p_de = 0.65 - 0.30*(t/(T-1))\n"
        "4.   If stagnation >= S: p_de = min(0.90, p_de + 0.30); F ~ U(0.65, 1.0); CR = 0.90\n"
        "     Else: F ~ U(0.45, 0.85); CR = 0.80\n"
        "5.   For i = 1 to P:   (EXACTLY 1 evaluation of J per particle per iteration -> fair NFE)\n"
        "6.     If U(0,1) < p_de OR (stagnation >= S AND pbest_score[i] >= P80(pbest_scores)):\n"
        "          Pick distinct r1, r2 != i; v_mut = pbest[i] + F*(gbest - pbest[i]) + F*(pbest[r1] - pbest[r2])\n"
        "          cand = clip(binomial_crossover(pbest[i], v_mut, CR), lb, ub)  # DE/current-to-best/1/bin\n"
        "       Else:\n"
        "          vel[i] = clip(w*vel[i] + c1*r1*(pbest[i]-x[i]) + c2*r2*(gbest-x[i]), -vmax, vmax)\n"
        "          cand   = clip(x[i] + vel[i], lb, ub)                            # PSO exploitation\n"
        "7.     Evaluate score = J(cand); update pbest, gbest (elitist selection on DE steps).\n"
        "8.   Reset stagnation = 0 if gbest improved by > 1e-6 else stagnation += 1.\n"
        "Return: gbest unpacked into (N, 3) anchor coordinates and convergence trace."
    )
    add_para(
        "To ensure zero data leakage, the Stage-2 RBF-Ridge residual bias corrector uses strictly 15 runtime Stage-1 "
        "observables—ground-truth NLOS counts are excluded completely: x_f = [x_hat, y_hat, z_hat, GDOP, HDOP, VDOP, "
        "log(1+VDOP), VDOP/HDOP, d_mean, d_std, d_min, d_max, r_rms, r_max, r_mean]. After z-score standardization fit "
        "solely on training data, design matrix Φ = [1, X_s, exp(−γ||X_s − C||^2)] with K = 40–45 RBF centers gives:"
    )
    add_equation("ridge")
    add_para(
        "All six optimizer×objective pairs in the 2×3 ablation run under identical budgets (NFE = 720) and 5 seeds "
        "({11, 22, 33, 44, 55}). Paired comparisons on identical held-out targets use two-sided Wilcoxon signed-rank "
        "tests [9] (α = 0.05) with Holm–Bonferroni step-down adjustment across the 21 tests in Table 10, alongside "
        "Cohen's d = mean(Δe) / std(Δe). In addition, a higher-budget check (NFE = 2,000, 3 seeds) in Room A tests "
        "for convergence or training-grid overfitting effects.",
        first_line_indent=0.14,
    )

    # =========================================================================
    # 5. SIMULATION ANALYSIS
    # =========================================================================
    add_h1("5. Simulation analysis")

    add_h2("5.1. Simulation setup")
    add_para(
        "Experiments run inside an open-source Python FastAPI and Three.js WebGL 3D Indoor Localization Laboratory "
        "[11]. Fig. 2 shows the interactive white-mode dashboard for Room A, and Fig. 3 illustrates the three "
        "architectural testbeds (all rooms have ceiling height fixed at 9 ft = 2.7432 m, denoted 2.74 m hereafter). "
        "Tables 4 and 5 list obstacle heights, public Decawave MDEK1001 dataset parameters, and solver settings."
    )
    add_figure(
        "fig0_simulation_web_setup.png",
        "Fig. 2.",
        "Interactive 3D WebGL simulation laboratory dashboard (white paper view) showing Room A (10 × 10 × 2.74 m), "
        "LOS rays, placement controls, and live 3D/horizontal/vertical error and GDOP/VDOP metrics.",
        width_in=6.15,
        framed=True,
    )
    add_figure(
        "fig1_room_architectures_3d.png",
        "Fig. 3.",
        "Three standardized architectural room testbeds (Room A: 10×10 m, Room B: 16×11 m, Room C: 17×11 m; H = 2.74 m).",
        width_in=6.78,
    )

    add_jestech_table(
        "Table 4",
        "Architectural testbeds, obstacle heights, and publicly available GitHub UWB benchmark logs.",
        headers=["Environment / Dataset", "Dimensions (m)", "Obstacles / Anchor Setup", "Samples / Frames", "Noise / Bias Model"],
        rows=[
            ["Room A (Square Lab)", "10.0 × 10.0 × 2.74", "2 full-height pillars + 1 rack (h=2.15 m)", "60 val (300/120 S2)", "σ=0.05–0.19; +0.45–0.55 m"],
            ["Room B (Rectangular Hall)", "16.0 × 11.0 × 2.74", "2 full-height cols + 2 racks (h=2.20 m)", "60 val (300/120 S2)", "σ=0.05–0.19; +0.45–0.55 m"],
            ["Room C (Elongated Corridor)", "17.0 × 11.0 × 2.74", "2 pillars + 2 partitions (h=2.35 m)", "60 val (300/120 S2)", "σ=0.05–0.19; +0.50–0.55 m"],
            ["AUVSL complex_out.csv [4]", "x∈[-1.3, 2.7], y∈[-1.6, 2.1]", "4 coplanar Decawave anchors (z≈0.145 m)", "1,324 frames", "Bias −0.029 m; σ=0.187 m"],
            ["AUVSL long_out.csv [4]", "x∈[-3.0, 2.1], y∈[-2.2, 2.8]", "4 coplanar Decawave anchors (z≈0.145 m)", "2,118 frames", "Bias −0.062 m; σ=0.198 m"],
        ],
        col_widths_in=[1.52, 1.44, 1.94, 1.02, 1.42],
        footnote="Racks and partitions in Rooms A–C terminate below the 2.74 m ceiling (2.15–2.35 m). S2 denotes Stage-2 train/test target split.",
        font_size=6.7,
    )

    add_jestech_table(
        "Table 5",
        "Experimental hyperparameters and equal-NFE configuration.",
        headers=["Category", "Parameter & Value", "Notes"],
        rows=[
            ["Estimator", "LLS (SVD) + TRF NLLS (ftol=xtol=gtol=1e-7)", "Closed-form init with bounded physical refinement"],
            ["DE (DE/best/1/bin)", "F = 0.65, CR = 0.80, pop_size = 20, max_iter = 35", "Exact NFE = 720/run (plus NFE = 2,000 check)"],
            ["PSO / A-DEPSO", "c_1 = c_2 = 1.49445, v_max = 0.20·(ub−lb), w: 0.90→0.40", "A-DEPSO adds p_de: 0.65→0.35 (+0.30 stall ≥ 4)"],
            ["COF-GDOP Grid & Wts", "K = 25 (A), 27 (B/C); λ_v=0.65, λ_95=0.25, λ_nlos=4.00, λ_m=0.50", "3×3×3 grid (margin 0.45 m) minus obstacle points"],
            ["Stage-2 Corrector", "15 runtime feats; Room A–C (K=45, γ=0.06, α=2.0)", "AUVSL: K=40, γ=0.05, α=5; B+C→A: K=45, γ=0.06, α=5"],
        ],
        col_widths_in=[1.28, 3.04, 3.02],
        footnote="Exact parameters implemented in scripts/run_revised_experiments.py.",
        font_size=6.8,
    )

    # 5.2 Benchmarks
    add_h2("5.2. Comparison of the model with benchmark methods")
    add_para(
        "Table 6 and Fig. 4(a) validate the Stage-1 estimator on 3,442 synchronized Decawave MDEK1001 frames from "
        "AUVSL/UWB-Localization [4]. Using identical anchors and measured noise σ, simulated horizontal RMSE matches "
        "the real logs within 1.3–1.6 cm (0.195–0.200 m real vs. 0.211–0.213 m simulated), while reproducing severe "
        "coplanar vertical amplification (VDOP = 51.66–111.86). However, the Gaussian simulator underestimates real "
        "vertical RMSE by 28–36% (0.5435 vs. 0.8488 m on complex_out.csv; 0.5570 vs. 0.7726 m on long_out.csv). "
        "This gap reflects unmodeled real-world error sources including non-Gaussian multipath tail skewness, "
        "elevation-dependent antenna radiation anisotropy, slight anchor-position survey error, and odometry time-"
        "synchronization jitter that are amplified strongly when VDOP exceeds 50."
    )
    add_jestech_table(
        "Table 6",
        "Validation of Stage-1 estimator and simulator against dual public GitHub UWB logs (AUVSL/UWB-Localization [4]).",
        headers=["Dataset / Source", "Frames (σ)", "3D Mean", "3D RMSE", "P95 3D", "XY RMSE", "Z RMSE", "GDOP / VDOP"],
        rows=[
            ["complex_out.csv (Public [4])", "1,324 (0.187 m)", f"{lc['public_metrics']['mean_3d_m']:.4f}", f"{lc['public_metrics']['rmse_3d_m']:.4f}", f"{lc['public_metrics']['p95_3d_m']:.4f}", f"{lc['public_metrics']['rmse_xy_m']:.4f}", f"{lc['public_metrics']['rmse_z_m']:.4f}", f"{lc['public_metrics']['mean_gdop']:.1f} / {lc['public_metrics']['mean_vdop']:.1f}"],
            ["Simulator Matched (complex)", "1,324 (0.187 m)", f"{lc['sim_matched_metrics']['mean_3d_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_3d_m']:.4f}", f"{lc['sim_matched_metrics']['p95_3d_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_xy_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_z_m']:.4f}", "Matched"],
            ["long_out.csv (Public [4])", "2,118 (0.198 m)", f"{ll['public_metrics']['mean_3d_m']:.4f}", f"{ll['public_metrics']['rmse_3d_m']:.4f}", f"{ll['public_metrics']['p95_3d_m']:.4f}", f"{ll['public_metrics']['rmse_xy_m']:.4f}", f"{ll['public_metrics']['rmse_z_m']:.4f}", f"{ll['public_metrics']['mean_gdop']:.1f} / {ll['public_metrics']['mean_vdop']:.1f}"],
            ["Simulator Matched (long)", "2,118 (0.198 m)", f"{ll['sim_matched_metrics']['mean_3d_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_3d_m']:.4f}", f"{ll['sim_matched_metrics']['p95_3d_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_xy_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_z_m']:.4f}", "Matched"],
        ],
        col_widths_in=[1.72, 1.08, 0.72, 0.72, 0.68, 0.72, 0.72, 0.98],
        footnote="Errors in metres. Values align with DW1000 studies [5], [6] (XY RMSE ≈ 0.15–0.20 m; coplanar 3D RMSE ≈ 0.40–0.87 m).",
        font_size=6.7,
    )
    add_figure(
        "fig_public_validation_corrector.png",
        "Fig. 4.",
        "(a) Dual-log validation across 3,442 public AUVSL/UWB-Localization frames [4]; (b) leak-free Stage-2 RBF-Ridge "
        "3D RMSE reduction across Rooms A, B, and C (15 runtime features, excluding ground-truth NLOS counts).",
        width_in=6.78,
    )

    # Open-room benchmark (Tables 7-8 + Fig. 5) — FIXED p = 0.3203!
    sb_a = cache["strategy_benchmark"]["room_a"]
    sb_rows = []
    for r in sb_a:
        ci = r.get("rmse_ci_95", r.get("ci_rmse", [0, 0]))
        sb_rows.append([
            r["strategy_name"], f"{r['mean_error']:.3f}", f"{r['median_error']:.3f}",
            f"{r['rmse']:.3f}", f"{r['p95_error']:.3f}", f"{r['max_error']:.3f}",
            f"{r['mean_gdop']:.2f}", f"{r['mean_vdop']:.2f}", f"[{ci[0]:.3f}, {ci[1]:.3f}]",
        ])
    add_jestech_table(
        "Table 7",
        "Open-room anchor placement benchmark (Room A: 10×10×2.74 m, N = 8, σ = 0.05 m, LOS only).",
        headers=["Strategy Topology", "Mean", "Median", "RMSE", "P95", "Max", "GDOP", "VDOP", "95% CI (RMSE)"],
        rows=sb_rows,
        col_widths_in=[2.14, 0.56, 0.56, 0.56, 0.56, 0.56, 0.62, 0.62, 1.16],
        footnote="Errors in metres over 40 stratified targets; 95% bootstrap CI (B = 1,000).",
        font_size=6.6,
    )
    add_figure(
        "fig2_strategy_benchmark_barchart.png",
        "Fig. 5.",
        "Open-room 3D RMSE and P95 positioning errors across nine anchor topologies in Rooms A and B (N = 8, LOS only).",
        width_in=6.72,
    )

    pt_a = cache["paired_tests"]["room_a"]
    pt_rows = []
    for p in pt_a:
        sig = "Yes" if p["wilcoxon_pvalue"] < 0.05 else "No"
        verd = "Stat. Equivalent" if p["wilcoxon_pvalue"] >= 0.05 else ("Inferior" if p["mean_difference_m"] > 0 else "Superior")
        pt_rows.append([
            p["candidate_name"], f"{p['mean_difference_m']:+.4f}", f"{p['percentage_change']:+.1f}%",
            f"{p['wilcoxon_statistic']:.1f}", f"{p['wilcoxon_pvalue']:.4f}", f"{p['cohens_d']:+.3f}", sig, verd,
        ])
    add_jestech_table(
        "Table 8",
        "Open-room paired Wilcoxon signed-rank tests versus staggered corner baseline (Room A, LOS only).",
        headers=["Candidate Strategy", "Mean Diff (m)", "% Change", "W", "p-value", "Cohen's d", "p<0.05?", "Verdict"],
        rows=pt_rows,
        col_widths_in=[2.14, 0.84, 0.72, 0.56, 0.66, 0.68, 0.58, 1.16],
        footnote="Negative Mean Diff indicates lower error than staggered corners [9]. Under open LOS conditions, DE vs. Corners is statistically equivalent (p = 0.3203, d = −0.198), whereas Coplanar Ceiling is significantly worse (p = 0.0083).",
        font_size=6.6,
    )

    # Full Fair 2x3 Ablation (Table 9 — 24 rows, Table 10 — fair pairwise Wilcoxon)
    add_para(
        "To separate the effect of the COF-GDOP objective from the choice of optimizer, Table 9 reports the complete "
        "2×3 equal-NFE ablation (DE, PSO, and A-DEPSO paired with both GDOP and COF-GDOP) alongside Coplanar Ceiling "
        "and Corner Staggered baselines. Two honest findings emerge. First, COF-GDOP—not A-DEPSO alone—is the primary "
        "driver of wall-mounted performance: switching from GDOP to COF-GDOP reduces held-out mean error significantly for "
        "both PSO (−14.3% to −21.0%, p_holm ≤ 0.00027) and A-DEPSO (−9.3% to −15.6%, p_holm ≤ 0.03125), while DE shows mixed "
        "sensitivity. Second, under COF-GDOP, A-DEPSO attains the lowest mean objective in Rooms A (3.761) and B "
        "(4.952), the lowest seed variance in all three rooms (SD = 0.134, 0.237, 0.191), and significantly lower "
        "held-out mean error than DE+COF-GDOP in Room C (−20.3%, p_holm = 0.00045) while Room B (−9.1%, p_raw = 0.01513) "
        "does not remain significant after Holm–Bonferroni correction (p_holm = 0.12102). Crucially, two objective–RMSE "
        "inversions reveal mild overfitting to the compact 25–27 point training grid: in Room A, PSO+COF-GDOP achieves "
        "lower held-out RMSE than A-DEPSO+COF-GDOP (0.521 vs. 0.618 m) despite a worse objective (4.128 vs. 3.761), "
        "and in Room C, DE+COF-GDOP achieves the lowest objective (5.633 vs. 5.936) yet highest RMSE (1.086 m). A "
        "higher-budget check in Room A (NFE = 2,000, 3 seeds) confirms this effect: PSO+COF-GDOP tightens its "
        "objective (4.128 → 3.947) while held-out RMSE worsens slightly across all three optimizers (DE: 0.690 ± "
        "0.079 m; PSO: 0.588 ± 0.054 m; A-DEPSO: 0.659 ± 0.001 m, obj. SD = 0.019). Re-running Room A at identical "
        "budget (NFE = 720, 5 seeds) on a denser 5×5×3 grid (K = 71 after removing 4 obstacle points) resolves both "
        "issues: objective and RMSE align monotonically (DE+COF: obj 4.332 ± 0.06, RMSE 0.391 ± 0.06 m, NLOS 29.0%; "
        "A-DEPSO+COF: 4.509 ± 0.15, 0.421 ± 0.07 m, 27.9%; PSO+COF: 4.573 ± 0.22, 0.422 ± 0.07 m, 28.7%), all three "
        "beat Coplanar Ceiling (0.561 m) by 25–30%, and optimizers are statistically equivalent (A-DEPSO vs. DE "
        "p = 0.814; vs. PSO p = 0.373).",
        first_line_indent=0.14,
    )

    t9_rows = []
    for rkey, rlbl in [("room_a", "A"), ("room_b", "B"), ("room_c", "C")]:
        rb = rb2[rkey]
        t9_rows.append([f"{rlbl}: Coplanar Ceiling*", "—", f"{rb['coplanar_ceiling']['rmse_3d']:.3f}", f"{rb['coplanar_ceiling']['rmse_z']:.3f}", f"{rb['coplanar_ceiling']['mean_vdop']:.2f}", f"{rb['coplanar_ceiling']['nlos_blocked_pct']:.1f}%", f"{rb['coplanar_ceiling']['wall_mount_penalty_m']:.3f}"])
        t9_rows.append([f"{rlbl}: Corner Staggered", "—", f"{rb['corner_staggered']['rmse_3d']:.3f}", f"{rb['corner_staggered']['rmse_z']:.3f}", f"{rb['corner_staggered']['mean_vdop']:.2f}", f"{rb['corner_staggered']['nlos_blocked_pct']:.1f}%", f"{rb['corner_staggered']['wall_mount_penalty_m']:.3f}"])
        for skey, slbl in [
            ("de_gdop", "DE (GDOP)"), ("pso_gdop", "PSO (GDOP)"), ("depso_gdop", "A-DEPSO (GDOP)"),
            ("de_cof", "DE (COF-GDOP)"), ("pso_cof", "PSO (COF-GDOP)"), ("depso_cof", "A-DEPSO (COF-GDOP)"),
        ]:
            s = rb[skey]
            t9_rows.append([f"{rlbl}: {slbl}", f"{s['obj_mean']:.3f}±{s['obj_std']:.2f}", f"{s['rmse_3d_mean']:.3f}±{s['rmse_3d_std']:.2f}", f"{s['rmse_z']:.3f}", f"{s['mean_vdop']:.2f}", f"{s['nlos_blocked_pct']:.1f}%", f"{s['wall_mount_penalty_m']:.3f}"])

    add_jestech_table(
        "Table 9",
        "Fair 2×3 equal-NFE ablation across obstructed Rooms A, B, and C (NFE = 720, 5 seeds, N = 8, σ = 0.05 m).",
        headers=["Room: Method", "Obj. (Mean±SD)", "3D RMSE (m)", "Z RMSE", "VDOP", "NLOS %", "Wall Dev. (m)"],
        rows=t9_rows,
        col_widths_in=[1.68, 1.14, 1.12, 0.72, 0.72, 0.84, 1.12],
        footnote="*Coplanar Ceiling (z = 2.70 m) is ceiling-mounted, clearing sub-ceiling racks/partitions (2.15–2.35 m); Wall Dev. (m) measures mean distance from perimeter walls (0.50 m band), not ceiling installability. Rooms B–C show elevated Coplanar VDOP (11.55 and 5.02) versus 1.33–1.66 for COF-GDOP layouts.",
        font_size=6.35,
        keep_together=False,
    )

    add_figure(
        "fig_depso_convergence.png",
        "Fig. 6.",
        "Same-objective COF-GDOP convergence curves (5-seed average, NFE = 720) comparing DE, PSO, and A-DEPSO across Rooms A, B, and C.",
        width_in=6.78,
    )
    add_figure(
        "fig_nlos_floorplan_comparison.png",
        "Fig. 7.",
        "Obstructed Room A floorplan comparing (a) Staggered Corner baseline (NLOS = 45.8%, RMSE = 0.790 m) versus "
        "(b) A-DEPSO+COF-GDOP (wall-mounted anchors steering around pillars and rack: NLOS = 34.5%, RMSE = 0.618 m).",
        width_in=6.62,
    )

    t10_rows = []
    hm = chk["holm_bonferroni_table10"]
    for rkey, rlbl in [("room_a", "A"), ("room_b", "B"), ("room_c", "C")]:
        wt = rb2[rkey]["wilcoxon_tests"]
        for ckey, clbl in [
            ("depso_cof_vs_de_cof", "A-DEPSO+COF vs. DE+COF"),
            ("depso_cof_vs_pso_cof", "A-DEPSO+COF vs. PSO+COF"),
            ("de_cof_vs_de_gdop", "DE+COF vs. DE+GDOP"),
            ("pso_cof_vs_pso_gdop", "PSO+COF vs. PSO+GDOP"),
            ("depso_cof_vs_depso_gdop", "A-DEPSO+COF vs. A-DEPSO+GDOP"),
            ("depso_cof_vs_corner", "A-DEPSO+COF vs. Corner"),
            ("depso_cof_vs_coplanar", "A-DEPSO+COF vs. Coplanar"),
        ]:
            w = wt[ckey]
            ph = hm[rkey][ckey]["p_holm"]
            t10_rows.append([
                f"{rlbl}: {clbl}", f"{w['mean_diff_m']:+.4f}", f"{w['pct_change']:+.1f}%",
                f"{w['wilcoxon_p']:.5f}", f"{ph:.5f}", f"{w['cohens_d']:+.3f}",
                "Yes" if ph < 0.05 else "No",
            ])
    add_jestech_table(
        "Table 10",
        "Paired Wilcoxon signed-rank tests with Holm–Bonferroni correction across all 21 pairwise comparisons.",
        headers=["Room: Pairwise Comparison", "Mean Diff (m)", "% Change", "p_raw", "p_holm", "Cohen's d", "Holm<0.05?"],
        rows=t10_rows,
        col_widths_in=[2.38, 0.90, 0.74, 0.80, 0.82, 0.82, 0.88],
        footnote="13 of 21 tests remain significant after Holm–Bonferroni correction (only Room B A-DEPSO+COF vs. DE+COF changes from p_raw=0.01513 to p_holm=0.12102). % Change reflects mean error across 60 targets (5-seed mean error vectors [9]), whereas Table 9 reports RMSE.",
        font_size=6.2,
        keep_together=False,
        cell_pad_tb=14,
    )

    # 5.3 Analysis based on anchor geometry, noise, and obstacles
    add_h2("5.3. Analysis based on anchor geometry, noise, and obstacles")
    add_h2("5.3.1. Ceiling-clearance physics under realistic noise and vertical stagger sweep")
    add_para(
        "Notably, Table 9 shows Coplanar Ceiling achieving lower raw 3D RMSE (0.561, 0.599, 0.654 m) than all "
        "wall-mounted strategies in Rooms A–C. This occurs because the metal racks (2.15–2.20 m) and partition walls "
        "(2.35 m) terminate below the ceiling (2.74 m), enabling ceiling anchors (z = 2.70 m) to clear above them "
        "(NLOS = 38.3–41.5% vs. 43.5–46.2% wall-mounted). To test whether realistic Decawave ranging noise reverses "
        "this ranking via VDOP amplification, Table 11 and Fig. 8 sweep σ = 0.05–0.19 m (matching [3], [4]). Coplanar "
        "Ceiling retains lower RMSE even at σ = 0.19 m because +0.45–0.55 m NLOS bias still exceeds σ·VDOP; however, "
        "to verify that the slight downward trend of DE+COF-GDOP in Room C (1.172 → 1.093 m) was not a seeding "
        "artifact, the sweep was repeated using strictly paired Common Random Numbers (CRN, identical unit-normal "
        "draws Z ~ N(0, 1) scaled by σ). The exact same monotonic decrease persisted, with 61.7% of targets clipped "
        "to room boundaries at all four noise levels—confirming deterministic sign cancellation between negative "
        "Gaussian noise draws and positive NLOS excess delay (+0.50 m) on boundary-constrained estimates."
    )
    nc_rows = []
    for rkey, rlbl in [("room_a", "A"), ("room_b", "B"), ("room_c", "C")]:
        for row in rev["noise_crossover"][rkey]:
            nc_rows.append([
                f"{rlbl} (σ={row['sigma_m']:.2f} m)",
                f"{row['coplanar_ceiling']['rmse_3d']:.3f} ({row['coplanar_ceiling']['rmse_z']:.3f})",
                f"{row['corner_staggered']['rmse_3d']:.3f} ({row['corner_staggered']['rmse_z']:.3f})",
                f"{row['de_cof']['rmse_3d']:.3f} ({row['de_cof']['rmse_z']:.3f})",
                f"{row['depso_cof']['rmse_3d']:.3f} ({row['depso_cof']['rmse_z']:.3f})",
            ])
    add_jestech_table(
        "Table 11",
        "Noise-regime sensitivity sweep (σ = 0.05–0.19 m) reporting 3D RMSE (Z RMSE) in metres across Rooms A, B, and C.",
        headers=["Room & Noise σ", "Coplanar Ceiling", "Corner Staggered", "DE + COF-GDOP", "A-DEPSO + COF-GDOP"],
        rows=nc_rows,
        col_widths_in=[1.34, 1.50, 1.50, 1.50, 1.50],
        footnote="Evaluated using the single best-objective anchor layout per optimizer from Table 9 on 60 unseen targets located in free space inside the obstructed rooms (CRN paired across σ). Because of finite-grid selection, Room A A-DEPSO+COF single-best RMSE (0.774 m) exceeds its 5-seed mean (0.618 m).",
        font_size=6.55,
    )
    add_figure(
        "fig_noise_crossover.png",
        "Fig. 8.",
        "3D RMSE versus LOS ranging noise σ (0.05–0.19 m) comparing ceiling-mounted Coplanar anchors against wall-mounted Corner, DE+COF-GDOP, and A-DEPSO+COF-GDOP layouts.",
        width_in=6.78,
    )

    add_para(
        "Table 12 and Fig. 9 isolate vertical stagger Δz = z_high − z_low in open Room A at σ = 0.05 m and σ = 0.15 m. "
        "Note that true-pose VDOP is purely geometric and invariant to σ (6.41 at Δz = 0.00 m down to 1.51 at "
        "Δz = 2.24 m), whereas estimated-pose VDOP (computed at p̂) varies with σ (12.16 vs. 15.10 at Δz = 0.00 m). "
        "The counter-intuitive spike at Δz = 0.25 m (Z RMSE = 0.599 / 0.892 m, exceeding Δz = 0.00 m's 0.126 / 0.241 m) "
        "stems directly from LLS initialization and box-bound clipping: at Δz = 0.00 m, 100% of LLS solves hit room "
        "bounds and fall back to the room midpoint (z = 1.37 m; 0.0% ceiling clipping), whereas at Δz = 0.25 m the "
        "matrix becomes barely invertible (38.3% / 63.3% LLS bound hits), driving 18.3% / 30.0% of TRF estimates to "
        "clip directly onto the ceiling plane (ẑ = 2.74 m). By Δz = 1.00 m, ceiling clipping drops to 0.0% / 3.3%.",
        first_line_indent=0.14,
    )
    true_vd_lookup = fchk["table12_vdop_true_all10"]
    st_rows = []
    for r5, r15 in zip(stag_05, stag_15):
        tvd = f"{true_vd_lookup[f'{r5['delta_z_m']:.2f}']:.2f}"
        st_rows.append([
            f"{r5['delta_z_m']:.2f}", f"{r5['z_low_m']:.2f} / {r5['z_high_m']:.2f}",
            tvd, f"{r5['rmse_z_m']:.3f}", f"{r5['mean_vdop']:.2f}",
            f"{r15['rmse_z_m']:.3f}", f"{r15['mean_vdop']:.2f}",
        ])
    add_jestech_table(
        "Table 12",
        "Vertical anchor stagger sweep in open Room A (H = 2.74 m, N = 8, 60 targets) showing true-pose vs. estimated-pose VDOP.",
        headers=["Δz (m)", "z_low / z_high (m)", "VDOP (true)", "Z (0.05)", "VDOP_est (0.05)", "Z (0.15)", "VDOP_est (0.15)"],
        rows=st_rows,
        col_widths_in=[0.80, 1.38, 0.94, 0.90, 1.16, 0.90, 1.26],
        footnote="All RMSE values in metres. VDOP (true) is evaluated at true target pose p and is independent of σ; VDOP_est is evaluated at estimated pose p̂.",
        font_size=6.55,
    )
    add_figure(
        "fig_vertical_stagger_vdop.png",
        "Fig. 9.",
        "Vertical anchor stagger Δz versus horizontal/vertical RMSE and mean VDOP in open Room A (σ = 0.05 m, H = 2.74 m).",
        width_in=6.10,
    )

    add_h2("5.3.2. Anchor densification scaling and fault tolerance")
    as_rows = []
    for rkey, rlbl in [("room_a", "Room A"), ("room_b", "Room B"), ("room_c", "Room C")]:
        pts = sorted(
            [r for r in cache["anchor_scaling"][rkey] if r["strategy_name"] == "Corner-Based Placement"],
            key=lambda x: x["n_anchors"],
        )
        prev = None
        for r in pts:
            delta = "Baseline" if prev is None else f"{r['rmse']-prev:+.3f} ({(r['rmse']-prev)/prev*100:+.1f}%)"
            prev = r["rmse"]
            as_rows.append([rlbl, f"N={r['n_anchors']}", f"{r['mean_error']:.3f}", f"{r['rmse']:.3f}", f"{r['p95_error']:.3f}", f"{r['mean_gdop']:.2f}", delta])
    add_jestech_table(
        "Table 13",
        "Anchor count scaling strictly for staggered Corner-Based placement (Rooms A, B, C; σ = 0.05 m, 40 targets).",
        headers=["Room", "Anchors", "Mean (m)", "RMSE (m)", "P95 (m)", "GDOP", "ΔRMSE vs. Prev"],
        rows=as_rows,
        col_widths_in=[0.88, 0.80, 0.90, 0.90, 0.90, 0.86, 2.10],
        footnote="Scaling N = 5 → 6 lowers RMSE by 19.6% (Room B, 0.146 → 0.117 m rounded) and 31.5% (Room C, 0.176 → 0.120 m rounded); beyond N = 6–8, returns taper toward 1/√N scaling [3], [7].",
        font_size=6.7,
    )
    add_figure(
        "fig4_anchor_count_elbow.png",
        "Fig. 10.",
        "Anchor count scaling elbow curve (N = 4, 5, 6, 8): (a) Corner-Based 3D RMSE vs. theoretical 1/√N trend; (b) P95 error in Room B.",
        width_in=6.72,
    )

    ab_rows = [
        [f"Omit Anchor A{it['removed_anchor_idx'] + 1}", f"{it['new_rmse']:.4f}", f"{it['delta_rmse']:+.4f}", f"{it['new_gdop']:.2f}", f"{it['impact_level']}"]
        for it in cache["ablation"]["ablations"]
    ]
    add_jestech_table(
        "Table 14",
        "Leave-one-out single-node fault tolerance for all eight anchors (Room A, staggered corners N = 8 → 7).",
        headers=["Ablation Case", "New RMSE (m)", "ΔRMSE (m)", "New GDOP", "Impact Level"],
        rows=ab_rows,
        col_widths_in=[1.72, 1.38, 1.38, 1.24, 1.62],
        footnote="Intact 8-anchor baseline RMSE = 0.0749 m. Removing any single anchor increases RMSE by ≤ 0.032 m; the tiny A7 value (−0.0015 m) reflects finite-sample Monte Carlo noise variation on 40 targets.",
        font_size=6.65,
    )
    add_figure(
        "fig8_ablation_and_sensitivity.png",
        "Fig. 11.",
        "(a) Leave-one-out anchor ablation impact (N = 8 → 7); (b) coordinate perturbation sensitivity ∂RMSE/∂a_i in Room A.",
        width_in=6.72,
    )

    # 5.4 Overall summary (Leak-free Stage-2 across Rooms A, B, C + Cross-room B+C -> A!)
    add_h2("5.4. Overall summary")
    add_para(
        "Table 15 reports strictly leak-free Stage-2 RBF-Ridge residual correction (15 runtime Stage-1 observables, "
        "no ground-truth NLOS count) using the best-objective anchor layout from Table 9 on a separate 300/120 target "
        "split (seeds 3001/3002; measurement seeds 4001/4002), alongside cross-room transfer trained on Rooms B+C "
        "with the 13 position-invariant features (removing horizontal coordinates x̂ and ŷ) and tested on unseen "
        "Room A. Within each room, Stage-2 reduces 3D RMSE by 48.5–60.2% across every layout (p < 0.0001). For "
        "cross-room Z-only transfer (B+C → A), Corner Staggered shows −29.6% RMSE drop yet p = 0.69058 because "
        "extreme outliers shrink (P95 Z: 1.404 → 0.777 m, max: 1.876 → 0.970 m) while median Z error actually worsens "
        "(0.198 → 0.331 m). Note also that on the planar AUVSL robot, including ẑ allows RBF-Ridge to learn the "
        "nearly constant tag height directly. Table 16 benchmarks RBF-Ridge against two zero-hardware baselines—"
        "Huber robust TRF NLS (f_scale = 0.10 m) and Linear Ridge (no RBF)—confirming that RBF-Ridge significantly "
        "outperforms both in all nine room×layout cases (p ≤ 0.0002)."
    )

    auv_cl_pct = ((t_cl["corrected_rmse_z_m"] - t_cl["stage1_rmse_z_m"]) / t_cl["stage1_rmse_z_m"]) * 100.0
    auv_lc_pct = ((t_lc["corrected_rmse_z_m"] - t_lc["stage1_rmse_z_m"]) / t_lc["stage1_rmse_z_m"]) * 100.0
    c_rows = [
        ["AUVSL: complex → long [4] (Z)", f"{t_cl['stage1_rmse_z_m']:.4f}", f"{t_cl['corrected_rmse_z_m']:.4f}", f"{auv_cl_pct:+.1f}%", f"{t_cl['wilcoxon_z']['wilcoxon_p']:.5f}", "Cross-trajectory*"],
        ["AUVSL: long → complex [4] (Z)", f"{t_lc['stage1_rmse_z_m']:.4f}", f"{t_lc['corrected_rmse_z_m']:.4f}", f"{auv_lc_pct:+.1f}%", f"{t_lc['wilcoxon_z']['wilcoxon_p']:.5f}", "Cross-trajectory*"],
    ]
    for rkey, rlbl in [("room_a", "A"), ("room_b", "B"), ("room_c", "C")]:
        for skey, slbl in [("coplanar_ceiling", "Coplanar"), ("corner_staggered", "Corner"), ("de_cof", "DE+COF"), ("depso_cof", "A-DEPSO+COF")]:
            v = cr[rkey][skey]
            c_rows.append([
                f"Room {rlbl}: {slbl} (3D)", f"{v['stage1_rmse_3d']:.4f}", f"{v['stage2_rmse_3d']:.4f}",
                f"{v['rmse_3d_pct_change']:+.1f}%", f"{v['wilcoxon_3d']['wilcoxon_p']:.5f}", "Per-room (300/120)",
            ])
    for skey, slbl in [("coplanar_ceiling", "Coplanar"), ("corner_staggered", "Corner"), ("depso_cof", "A-DEPSO+COF")]:
        v = cx[skey]
        c_rows.append([
            f"B+C → A: {slbl} (3D)", f"{v['stage1_rmse_3d']:.4f}", f"{v['stage2_rmse_3d']:.4f}",
            f"{v['rmse_3d_pct_change']:+.1f}%", f"{v['wilcoxon_3d']['wilcoxon_p']:.5f}", "Cross-room (600/120)",
        ])
        c_rows.append([
            f"B+C → A: {slbl} (Z-only)", f"{v['stage1_rmse_z']:.4f}", f"{v['stage2_rmse_z']:.4f}",
            f"{v['rmse_z_pct_change']:+.1f}%", f"{v['wilcoxon_z']['wilcoxon_p']:.5f}", "Cross-room (600/120)",
        ])

    add_jestech_table(
        "Table 15",
        "Leak-free Stage-1 versus Stage-2 RBF-Ridge residual bias correction (15 runtime features, no ground-truth NLOS count).",
        headers=["Scenario & Metric", "Stage-1 (m)", "Stage-2 (m)", "% Δ RMSE", "Wilcoxon p", "Evaluation Split"],
        rows=c_rows,
        col_widths_in=[2.24, 0.84, 0.84, 0.82, 0.88, 1.72],
        footnote="*AUVSL Jackal is a planar ground robot (nearly constant tag height z), so ẑ lets RBF-Ridge recover constant height rather than arbitrary-3D generalization. Per-room runs use the best-objective layout per optimizer on 300/120 targets (seeds 3001/3002); B+C→A removes x̂ and ŷ (13 features).",
        font_size=6.15,
        keep_together=False,
    )

    b_rows = []
    s2b = chk["stage2_baselines"]
    for rk, rlbl in [("room_a", "Room A"), ("room_b", "Room B"), ("room_c", "Room C")]:
        for lk, llbl in [("coplanar_ceiling", "Coplanar"), ("corner_staggered", "Corner"), ("depso_cof", "A-DEPSO+COF")]:
            v = s2b[rk][lk]
            b_rows.append([
                f"{rlbl}: {llbl}", f"{v['unweighted_nlls_rmse']:.3f}", f"{v['huber_nlls_rmse']:.3f}",
                f"{v['linear_ridge_rmse']:.3f}", f"{v['rbf_ridge_rmse']:.3f}",
                f"{v['rbf_vs_lin_p']:.4f}", f"{v['rbf_vs_huber_p']:.4f}",
            ])
    add_jestech_table(
        "Table 16",
        "Comparison of Stage-2 RBF-Ridge against zero-hardware baselines: unweighted TRF NLLS, Huber robust NLS, and Linear Ridge (3D RMSE, m).",
        headers=["Room: Layout", "NLLS", "Huber NLS", "Linear Ridge", "RBF-Ridge", "p (vs. Lin.)", "p (vs. Huber)"],
        rows=b_rows,
        col_widths_in=[1.62, 0.78, 0.90, 1.00, 0.92, 1.04, 1.08],
        footnote="Identical 300/120 splits and 15 leak-free runtime features (no training required for Huber NLS, f_scale = 0.10 m). All 18 pairwise comparisons remain significant after Holm–Bonferroni correction (max p_holm = 0.000202 < 0.05).",
        font_size=6.5,
        cell_pad_tb=17,
    )

    # =========================================================================
    # 6. CONCLUSION AND FUTURE SCOPE
    # =========================================================================
    add_h1("6. Conclusion and future scope")
    add_para(
        "This study examined anchor placement optimization and leak-free residual bias correction for 3D Ultra-Wideband "
        "localization in low-ceiling (2.74 m), obstructed indoor environments without additional tag sensors. Four "
        "empirical conclusions follow from the verified experiments. First (PS-1), coplanar anchor arrays amplify "
        "VDOP both in simulation (12.16–15.10) and on 3,442 public Decawave MDEK1001 frames (51.66–111.86; Z RMSE = "
        "0.773–0.849 m); staggering alternating anchors by Δz ≥ 1.0 m reduces VDOP to 2.26, and full staggering "
        "(Δz = 2.24 m) reaches VDOP = 1.51 and Z RMSE = 0.060 m at σ = 0.05 m (0.174 m at σ = 0.15 m). Second (PS-2), "
        "a fair 2×3 ablation at equal budget (NFE = 720, 5 seeds) shows that the COF-GDOP objective—rather than the "
        "hybrid search operator alone—drives most wall-mounted accuracy gains (reducing PSO mean error by 14.3–21.0% and "
        "A-DEPSO mean error by 9.3–15.6% relative to GDOP-only search, p_holm ≤ 0.03125). Under COF-GDOP, A-DEPSO yields the "
        "lowest seed variance in all three rooms and lower mean error than DE+COF-GDOP in Room C (−20.3%, "
        "p_holm = 0.00045); Room B (−9.1%, p_raw = 0.01513) does not survive Holm–Bonferroni correction "
        "(p_holm = 0.12102), while PSO+COF-GDOP attains lower Room A RMSE (0.521 m vs. 0.618 m). "
        "A higher-budget check (NFE = 2,000) confirmed mild overfitting to the compact 25–27 point grid, whereas "
        "expanding Room A to a 5×5×3 grid (K = 71, NFE = 720) eliminated objective–RMSE inversion, cut wall-mounted "
        "RMSE to 0.391–0.422 m (NLOS 27.9–29.0%), and equalized all three optimizers (p ≥ 0.373)."
    )
    add_para(
        "Third (PS-3), on the 3×3×3 grid, ceiling-mounted coplanar anchors achieve lower raw RMSE (0.561–0.654 m) "
        "than wall-mounted layouts across σ = 0.05–0.19 m because racks and partitions (2.15–2.35 m) sit below the "
        "2.74 m ceiling despite elevated VDOP (up to 11.55); however, denser 5×5×3 COF-GDOP sampling (K = 71) in Room A "
        "reverses this ranking (0.391–0.422 m vs. 0.561 m). Where perimeter wall-mounting is required on the 3×3×3 "
        "grid, A-DEPSO+COF-GDOP lowers 3D RMSE by 14.0–21.8% relative to staggered corners (Table 9; mean-error change "
        "−17.8% to −21.9%, p_holm ≤ 0.01425 in Table 10). Fourth (PS-4), removing ground-truth NLOS counts from the "
        "Stage-2 RBF-Ridge corrector preserves 48.5–60.2% per-room 3D RMSE reduction across all three rooms and "
        "layouts (p < 0.0001), outperforming both Huber robust NLS and Linear Ridge (max p_holm = 0.000202), while "
        "cross-room transfer tests (B+C → A) show that the corrector requires site-specific calibration rather than "
        "zero-shot transfer.",
        first_line_indent=0.14,
    )
    add_para(
        "Practical guidance and future scope: In open low-ceiling spaces, staggered corners (N = 6–8, Δz ≥ 1.0 m) "
        "provide balanced conditioning and single-node fault tolerance (≤ 0.032 m degradation under outage). When "
        "sub-ceiling obstacles exist and ceiling installation is feasible, ceiling arrays paired with per-room "
        "Stage-2 bias correction yield the lowest tested RMSE (0.255–0.300 m); when wall-mounting is mandated, "
        "COF-GDOP optimization plus per-room Stage-2 correction lowers RMSE from 0.718–1.052 m (uncorrected corners) "
        "to 0.302–0.420 m. Future work should validate on arbitrary-height 3D hardware datasets such as Bregar's "
        "DW1000 benchmark [3], evaluate full-height obstacles and dynamic human shadowing, and compare RBF-Ridge "
        "against CIR-based XGBoost [10], [14] when waveform logs are available.",
        first_line_indent=0.14,
    )

    # =========================================================================
    # REFERENCES (23 verified citations, JESTECH style)
    # =========================================================================
    add_h1("References")
    refs = [
        "[1] N.E. Klepeis, W.C. Nelson, W.R. Ott, J.P. Robinson, A.M. Tsang, P. Switzer, J.V. Behar, S.C. Hern, W.H. Engelmann, The National Human Activity Pattern Survey (NHAPS): a resource for assessing exposure to environmental pollutants, J. Expo. Anal. Environ. Epidemiol. 11 (3) (2001) 231–252, https://doi.org/10.1038/sj.jea.7500165.",
        "[2] F. Zafari, A. Gkelias, K.K. Leung, A survey of indoor localization systems and technologies, IEEE Commun. Surveys Tuts. 21 (3) (2019) 2568–2599, https://doi.org/10.1109/COMST.2019.2911558.",
        "[3] K. Bregar, Indoor UWB positioning and position tracking data set, Sci. Data 10 (2023), https://doi.org/10.1038/s41597-023-02639-5.",
        "[4] AUVSL (Autonomous Unmanned Vehicle Systems Lab), Jackal ad-hoc ultra-wideband localization (Decawave MDEK1001 dataset: complex_out.csv and long_out.csv), GitHub Repository, https://github.com/AUVSL/UWB-Localization.",
        "[5] N. Zhou, M. Si, D. Li, C.K. Seow, J. Mi, An indoor UWB 3D positioning method for coplanar base stations, Sensors 22 (24) (2022) 9634, https://doi.org/10.3390/s22249634.",
        "[6] M. Delamare, R. Boutteau, X. Savatier, N. Iriart, Static and dynamic evaluation of an UWB localization system for industrial applications, Sci 2 (2) (2020) 23, https://doi.org/10.3390/sci2020023.",
        "[7] P. Grasso, M.S. Innocente, J.J. Tai, O. Haas, A.M. Dizqah, Analysis and accuracy improvement of UWB-TDoA-based indoor positioning system, Sensors 22 (23) (2022) 9136, https://doi.org/10.3390/s22239136.",
        "[8] R. Storn, K. Price, Differential evolution – a simple and efficient heuristic for global optimization over continuous spaces, J. Global Optim. 11 (4) (1997) 341–359, https://doi.org/10.1023/A:1008202821328.",
        "[9] F. Wilcoxon, Individual comparisons by ranking methods, Biometrics Bull. 1 (6) (1945) 80–83, https://doi.org/10.2307/3001968.",
        "[10] T. Chen, C. Guestrin, XGBoost: a scalable tree boosting system, in: Proc. 22nd ACM SIGKDD Int. Conf. Knowl. Discovery Data Mining (KDD), 2016, pp. 785–794, https://doi.org/10.1145/2939672.2939785.",
        "[11] Ragini V S, 3D indoor localization & anchor placement simulation laboratory, GitHub Repository, https://github.com/inigar23/indoor-localization.",
        "[12] M. Si, Y. Wang, N. Zhou, C. Seow, H. Siljak, A hybrid indoor altimetry based on barometer and UWB, Sensors 23 (9) (2023) 4180, https://doi.org/10.3390/s23094180.",
        "[13] L. Bao, K. Li, J. Lee, W. Dong, W. Li, K. Shin, W. Kim, An enhanced indoor three-dimensional localization system with sensor fusion based on ultra-wideband ranging and dual barometer altimetry, Sensors 24 (11) (2024) 3341, https://doi.org/10.3390/s24113341.",
        "[14] A.F. Majeed, R. Arsat, M.A. Baharudin, N.M.A. Latiff, A. Albaidhani, XGBoost based multiclass NLOS channels identification in UWB indoor positioning system, Comput. Syst. Sci. Eng. (2024), https://doi.org/10.32604/csse.2024.058741.",
        "[15] J. Kennedy, R. Eberhart, Particle swarm optimization, in: Proc. IEEE Int. Conf. Neural Networks (ICNN), vol. 4, 1995, pp. 1942–1948, https://doi.org/10.1109/ICNN.1995.488968.",
        "[16] W.-J. Zhang, X.-F. Xie, DEPSO: hybrid particle swarm with differential evolution operator, in: Proc. IEEE Int. Conf. Systems, Man and Cybernetics (SMC), vol. 4, 2003, pp. 3816–3821.",
        "[17] H. Pan, X. Qi, M. Liu, L. Liu, Indoor scenario-based UWB anchor placement optimization method for indoor localization, Expert Syst. Appl. 205 (2022) 117723, https://doi.org/10.1016/j.eswa.2022.117723.",
        "[18] M. Pant, R. Thangaraj, C. Grosan, A. Abraham, Hybrid differential evolution-particle swarm optimization algorithm for solving global optimization problems, in: Proc. 3rd Int. Conf. Digital Information Management (ICDIM), 2008, pp. 18–24, https://doi.org/10.1109/ICDIM.2008.4746766.",
        "[19] S. Wang, M. Gao, L. Li, D. Lv, Y. Li, UWB base station deployment optimization method considering NLOS effects based on Levy flight-improved particle swarm optimizer, Sensors 25 (6) (2025) 1785, https://doi.org/10.3390/s25061785.",
        "[20] K.S. Anusha, R. Ramanathan, M. Jayakumar, Device free localisation techniques in indoor environments, Defence Sci. J. 69 (4) (2019) 378–388, https://doi.org/10.14429/dsj.69.13214.",
        "[21] D. Zhang, Z. Fang, L. Chen, H. Sun, Y. Wang, Research on an improved DV-HOP localization algorithm based on PSODE in WSN, J. Commun. 10 (9) (2015) 728–733, https://doi.org/10.12720/jcm.10.9.728-733.",
        "[22] S.R. Sujatha, M. Siddappa, Node localization method for wireless sensor networks based on hybrid optimization of particle swarm optimization and differential evolution, IOSR J. Comput. Eng. 19 (2) (2017) 7–12, https://doi.org/10.9790/0661-1902030712.",
        "[23] D. Han, Y. Yu, K.-C. Li, R.F. de Mello, Enhancing the sensor node localization algorithm based on improved DV-Hop and DE algorithms in wireless sensor networks, Sensors 20 (2) (2020) 343, https://doi.org/10.3390/s20020343.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Inches(0.24)
        p.paragraph_format.first_line_indent = Inches(-0.24)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0.6)
        p.paragraph_format.line_spacing = 0.99
        add_hyperlink_styled_ref(p, ref, font_size=6.55)
        mark_last(2)

    final_sect_pr = body.find(qn("w:sectPr"))
    base_sect_pr = copy.deepcopy(final_sect_pr)
    children = [el for el in list(body) if el.tag != qn("w:sectPr")]
    assert len(col_tags) == len(children), f"Tag mismatch: {len(col_tags)} vs {len(children)}"

    first_break = True
    for i in range(len(children) - 1):
        if col_tags[i] != col_tags[i + 1]:
            insert_section_break_after(children[i], col_tags[i], base_sect_pr, continuous=True, keep_title_pg=first_break)
            first_break = False
    body.replace(final_sect_pr, make_sect_pr(col_tags[-1], base_sect_pr, continuous=True, keep_title_pg=False))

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

    print(f"Saved revised JESTECH 2-col DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size} bytes)")


if __name__ == "__main__":
    build_jestech_paper()
