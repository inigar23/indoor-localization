"""
Build the complete Elsevier / JESTECH-formatted 2-column research manuscript:
  Indoor_Localization_JESTECH_2Column_Paper.docx

Modeled faithfully on the attached reference paper (K.S. Anusha, R. Ramanathan,
M. Jayakumar, Engineering Science and Technology, an International Journal 23
(2020) 483-493):
  - NO '*' above student author name; NO fake Elsevier logo/copyright/dates
  - Exact affiliation order: Department of Computer and Communication Engineering,
    Amrita School of Engineering, Coimbatore, Amrita Vishwa Vidyapeetham, 641112, India
  - Page 1 left-aligned Title/Author/Affiliation + 2-col front matter (left Keywords
    & Manuscript info, right ABSTRACT) + bottom-left email footnote
  - Exact JESTECH section headings & order:
      1. Introduction  (Statistics -> Existing methods -> Problems -> Proposed solution
                        [energized pitch] -> Highlights bullets -> Organization)
      2. Related works
      3. Problem formulation
      4. Proposed ceiling-aware hybrid DE-PSO (A-DEPSO) approach
         4.1. Vectorized ray-AABB NLOS model and COF-GDOP fitness
         4.2. Adaptive hybrid DE-PSO and physics-guided bias correction
      5. Simulation analysis
         5.1. Simulation setup  (Figs. 2-3 + Tables 4-5 ABOVE results)
         5.2. Comparison of the model with benchmark methods
         5.3. Analysis based on anchor geometry and obstacles
              5.3.1. Vertical stagger threshold and ceiling trap analysis
              5.3.2. Anchor densification scaling and fault tolerance
         5.4. Overall summary
      6. Conclusion and future scope
      References  (23 verified citations, JESTECH style, clickable-blue DOIs)
  - True Elsevier 3-line booktabs tables (NO vertical borders, NO zebra fills,
    left-aligned bold 'Table X' / caption flush above table, compact table footnote below
    carrying column definitions, benchmark comparison, and Problem Statement alignment)
  - True editable Microsoft Word OMML display equations (1)-(7) + rich inline math
  - Restyled 300-DPI white serif figures with captions below ('Fig. X.')
  - Fixes Table 12 to filter strictly to Corner-Based Placement across Rooms A, B, and C.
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
NOV_PATH = REPO_ROOT / "data" / "novelty_experiments.json"
CACHE_PATH = REPO_ROOT / "data" / "experiments_cache.pkl"
FIG_DIR = REPO_ROOT / "Research_Figures"

OUT_DOCX = REPO_ROOT / "Indoor_Localization_JESTECH_2Column_Paper.docx"
DESKTOP_DOCX = Path(r"C:\Users\Ragini V S\OneDrive\Desktop\Indoor_Localization_JESTECH_2Column_Paper.docx")
DOWNLOADS_DOCX = Path(r"C:\Users\Ragini V S\Downloads\Indoor_Localization_JESTECH_2Column_Paper.docx")

BLACK = RGBColor(0, 0, 0)
MUTED = RGBColor(71, 85, 105)
ACCENT_BLUE = RGBColor(0, 92, 169)  # Classic Elsevier subtle link blue


def add_page_number_field(paragraph, font_size: float = 7.8):
    run = paragraph.add_run()
    run.font.name = "Times New Roman"
    run.font.size = Pt(font_size)
    run.font.color.rgb = BLACK
    fld1 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instr = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>')
    fld2 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    fld3 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run._r.extend([fld1, instr, fld2, fld3])


def set_cell_margins(cell, top=42, bottom=42, left=60, right=60):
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
    """Pure Elsevier JESTECH 3-line booktabs table: NO vertical borders, NO fills."""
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
    # Subtle thin rule strictly under the header row (row 0)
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
        cols.set(qn("w:space"), "330")  # ~0.23 in crisp JESTECH gutter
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


def add_hyperlink_styled_ref(paragraph, ref_text: str, font_size: float = 7.4):
    """Renders reference line with subtle Elsevier-blue URL/DOI styling."""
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
    with open(NOV_PATH, "r", encoding="utf-8") as f:
        nov = json.load(f)
    with open(CACHE_PATH, "rb") as f:
        cache = pickle.load(f)

    doc = docx.Document()
    body = doc.element.body

    # Track exact desired column count per top-level body element (1 or 2)
    # Using a marker list synced with body child additions
    col_tags: List[int] = []

    def mark_last(n_cols: int):
        # Record col tag for every newly appended element not yet tagged
        children = [el for el in list(body) if el.tag != qn("w:sectPr")]
        while len(col_tags) < len(children):
            col_tags.append(n_cols)

    # Page margins matching JESTECH dense 2-column geometry (0.58 in L/R -> 7.34 in text width)
    for sec in doc.sections:
        sec.top_margin = Inches(0.60)
        sec.bottom_margin = Inches(0.56)
        sec.left_margin = Inches(0.58)
        sec.right_margin = Inches(0.58)
        sec.header_distance = Inches(0.28)
        sec.footer_distance = Inches(0.26)
        sec.different_first_page_header_footer = True

        # Page 1 subtle footer: email note cleanly at bottom-left (NO '*' above student name!)
        fp_ftr = sec.first_page_footer.paragraphs[0]
        fp_ftr.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fp_ftr.paragraph_format.space_before = Pt(2)
        fp_ftr._p.get_or_add_pPr().append(parse_xml(
            f'<w:pBdr {nsdecls("w")}><w:top w:val="single" w:sz="4" w:space="3" w:color="64748B"/></w:pBdr>'
        ))
        rf1 = fp_ftr.add_run("E-mail address: ")
        rf1.font.name = "Times New Roman"
        rf1.font.size = Pt(7.6)
        rf1.font.color.rgb = MUTED
        rf2 = fp_ftr.add_run("cb.en.u4cce25133@cb.students.amrita.edu")
        rf2.font.name = "Times New Roman"
        rf2.font.size = Pt(7.6)
        rf2.font.color.rgb = ACCENT_BLUE
        rf3 = fp_ftr.add_run("   |   Code & Dataset Scripts: ")
        rf3.font.name = "Times New Roman"
        rf3.font.size = Pt(7.6)
        rf3.font.color.rgb = MUTED
        rf4 = fp_ftr.add_run("https://github.com/inigar23/indoor-localization")
        rf4.font.name = "Times New Roman"
        rf4.font.size = Pt(7.6)
        rf4.font.color.rgb = ACCENT_BLUE

        # Subsequent pages: clean JESTECH running header with page number right
        hdr_tbl = sec.header.add_table(rows=1, cols=2, width=Inches(7.34))
        hdr_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_fixed_width(hdr_tbl, [6.64, 0.70])
        hc0, hc1 = hdr_tbl.rows[0].cells
        set_cell_margins(hc0, top=0, bottom=30, left=0, right=0)
        set_cell_margins(hc1, top=0, bottom=30, left=0, right=0)
        set_cell_border(hc0, bottom=(4, "94A3B8"))
        set_cell_border(hc1, bottom=(4, "94A3B8"))
        hp0 = hc0.paragraphs[0]
        hp0.alignment = WD_ALIGN_PARAGRAPH.LEFT
        hr = hp0.add_run("Ragini V S  /  Ceiling-Aware Hybrid DE-PSO Anchor Placement for 3D UWB Indoor Localization")
        hr.font.name = "Times New Roman"
        hr.font.size = Pt(7.6)
        hr.font.italic = True
        hr.font.color.rgb = MUTED
        hp1 = hc1.paragraphs[0]
        hp1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        add_page_number_field(hp1, font_size=7.8)
        # Clear empty default header paragraph height
        hp_empty = sec.header.paragraphs[0]
        hp_empty.paragraph_format.space_before = Pt(0)
        hp_empty.paragraph_format.space_after = Pt(0)
        hp_empty._p.get_or_add_pPr().append(parse_xml(
            f'<w:spacing {nsdecls("w")} w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>'
        ))

    # Helper builders
    def add_h1(text: str):
        """JESTECH Section Heading: bold, sentence case, 9.8 pt ('1. Introduction')."""
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(9.5)
        p.paragraph_format.space_after = Pt(3.0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.8)
        r.font.bold = True
        r.font.color.rgb = BLACK
        mark_last(2)

    def add_h2(text: str):
        """JESTECH Subsection Heading: bold italic, sentence case, 8.6 pt ('4.1. ...')."""
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(6.5)
        p.paragraph_format.space_after = Pt(2.2)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(8.6)
        r.font.bold = True
        r.font.italic = True
        r.font.color.rgb = BLACK
        mark_last(2)

    def add_para(text: str, first_line_indent: float = 0.0, bold_prefix: str = "", size: float = 8.4, space_after: float = 3.2):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.11
        if first_line_indent > 0:
            p.paragraph_format.first_line_indent = Inches(first_line_indent)
        if bold_prefix:
            bp = bold_prefix if bold_prefix.endswith(" ") else bold_prefix + " "
            append_rich_text(p, bp, font_size=size, base_bold=True, color=BLACK)
        append_rich_text(p, text, font_size=size, color=BLACK)
        mark_last(2)

    def add_bullet(bold_prefix: str, text: str, size: float = 8.1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.18)
        p.paragraph_format.first_line_indent = Inches(-0.11)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2.0)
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

    def add_equation(eq_key: str, full_width: bool = False):
        w = 6.95 if full_width else 3.52
        add_omml_equation_block(doc, eq_key, width_in=w)
        # Tighten top/bottom cell padding for compact JESTECH flow
        tbl = doc.tables[-1]
        for cell in tbl.rows[0].cells:
            set_cell_margins(cell, top=32, bottom=32, left=10, right=10)
        # Compact equation number font slightly in 2-col mode
        for r in tbl.rows[0].cells[1].paragraphs[0].runs:
            r.font.size = Pt(8.3 if full_width else 8.0)
        mark_last(1 if full_width else 2)

    def add_code_block(text: str):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.12)
        p.paragraph_format.right_indent = Inches(0.12)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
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
        r.font.size = Pt(7.5)
        r.font.color.rgb = BLACK
        mark_last(1)

    def add_figure(filename: str, fig_num: str, caption_text: str, width_in: float = 6.50, full_width: bool = True, framed: bool = False):
        img_path = FIG_DIR / filename
        if not img_path.exists():
            return
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(5.5)
        p.paragraph_format.space_after = Pt(2.0)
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
        mark_last(1 if full_width else 2)

        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER if full_width else WD_ALIGN_PARAGRAPH.JUSTIFY
        cp.paragraph_format.space_before = Pt(0)
        cp.paragraph_format.space_after = Pt(5.5)
        cp.paragraph_format.line_spacing = 1.06
        append_rich_text(cp, f"{fig_num} ", font_size=7.6, base_bold=True, color=BLACK)
        append_rich_text(cp, caption_text, font_size=7.6, color=BLACK)
        mark_last(1 if full_width else 2)

    def add_jestech_table(
        table_num: str,
        title: str,
        headers: List[str],
        rows: List[List[str]],
        col_widths_in: List[float],
        note_text: str = "",
        font_size: float = 7.0,
    ):
        """
        Authentic Elsevier / JESTECH table style:
          - Full width (7.34 in) cleanly in a 1-col continuous section
          - Left-aligned bold 'Table X' on line 1 + normal description on line 2
          - Pure white 3-line booktabs borders (top 1pt, hdr bottom 0.5pt, bottom 1pt)
          - Compact italic footnote directly beneath carrying column/benchmark/PS summary
        """
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        cp.paragraph_format.space_before = Pt(6.5)
        cp.paragraph_format.space_after = Pt(2.0)
        cp.paragraph_format.line_spacing = 1.08
        cp.paragraph_format.keep_with_next = True
        r_num = cp.add_run(f"{table_num}\n")
        r_num.font.name = "Times New Roman"
        r_num.font.size = Pt(7.9)
        r_num.font.bold = True
        r_num.font.color.rgb = BLACK
        append_rich_text(cp, title, font_size=7.7, color=BLACK)
        mark_last(1)

        tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_fixed_width(tbl, col_widths_in)
        set_elsevier_booktabs_table(tbl)

        for i, h in enumerate(headers):
            c = tbl.rows[0].cells[i]
            set_cell_margins(c, top=42, bottom=40, left=42, right=42)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.04
            append_rich_text(p, h, font_size=font_size, base_bold=True, color=BLACK)

        for r_idx, row in enumerate(rows):
            trPr = tbl.rows[r_idx + 1]._tr.get_or_add_trPr()
            trPr.append(OxmlElement("w:cantSplit"))
            for c_idx, val in enumerate(row):
                c = tbl.rows[r_idx + 1].cells[c_idx]
                set_cell_margins(c, top=28, bottom=28, left=40, right=40)
                p = c.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx == 0 else WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.03
                if len(rows) <= 13 and r_idx < len(rows) - 1:
                    p.paragraph_format.keep_with_next = True
                append_rich_text(p, str(val), font_size=font_size - 0.1, color=BLACK)
        tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for c in tbl.rows[0].cells:
            c.paragraphs[0].paragraph_format.keep_with_next = True
        mark_last(1)

        if note_text:
            np_p = doc.add_paragraph()
            np_p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            np_p.paragraph_format.space_before = Pt(1.8)
            np_p.paragraph_format.space_after = Pt(5.0)
            np_p.paragraph_format.line_spacing = 1.05
            append_rich_text(np_p, "Note: ", font_size=6.8, base_bold=True, base_italic=True, color=MUTED)
            append_rich_text(np_p, note_text, font_size=6.8, base_italic=True, color=MUTED)
            mark_last(1)

    # Pull verified numeric records
    pv = nov["public_validation"]
    lc = pv["complex_out"]
    ll = pv["long_out"]
    t_cl = pv["cross_trajectory_corrector"]["train_complex_test_long"]
    t_lc = pv["cross_trajectory_corrector"]["train_long_test_complex"]
    cr_a = nov["corrector_room_a_nlos"]

    # =========================================================================
    # PAGE 1: JESTECH-STYLE HEADER, AUTHOR (NO '*'), EXACT AFFILIATION,
    #         TWO-COLUMN FRONT MATTER (ARTICLE INFO / KEYWORDS | ABSTRACT)
    # =========================================================================
    p_mast = doc.add_paragraph()
    p_mast.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_mast.paragraph_format.space_before = Pt(0)
    p_mast.paragraph_format.space_after = Pt(8)
    p_mast._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="3" w:color="334155"/></w:pBdr>'
    ))
    rm = p_mast.add_run("Research Manuscript  |  Formatted following JESTECH two-column journal structure")
    rm.font.name = "Times New Roman"
    rm.font.size = Pt(7.8)
    rm.font.italic = True
    rm.font.color.rgb = MUTED
    mark_last(1)

    p_type = doc.add_paragraph()
    p_type.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_type.paragraph_format.space_before = Pt(2)
    p_type.paragraph_format.space_after = Pt(3)
    rtp = p_type.add_run("Full Length Article")
    rtp.font.name = "Times New Roman"
    rtp.font.size = Pt(9.2)
    rtp.font.color.rgb = BLACK
    mark_last(1)

    # Left-aligned Title (matching Anusha et al., JESTECH 2020)
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(7)
    p_title.paragraph_format.line_spacing = 1.12
    rtit = p_title.add_run(
        "Ceiling-aware hybrid DE-PSO anchor placement and physics-guided vertical bias "
        "correction for 3D ultra-wideband indoor localization"
    )
    rtit.font.name = "Times New Roman"
    rtit.font.size = Pt(17.0)
    rtit.font.bold = False  # Clean Elsevier Gulliver-like weight
    rtit.font.color.rgb = BLACK
    mark_last(1)

    # Author line — NO '*' above Ragini's name!
    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_auth.paragraph_format.space_before = Pt(0)
    p_auth.paragraph_format.space_after = Pt(3)
    rauth = p_auth.add_run("Ragini V S")
    rauth.font.name = "Times New Roman"
    rauth.font.size = Pt(11.5)
    rauth.font.color.rgb = BLACK
    mark_last(1)

    # Exact Amrita affiliation format matching Anusha et al. (Department, School, City, University, Pincode, Country)
    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_aff.paragraph_format.space_before = Pt(0)
    p_aff.paragraph_format.space_after = Pt(9)
    raff = p_aff.add_run(
        "Department of Computer and Communication Engineering, Amrita School of Engineering, "
        "Coimbatore, Amrita Vishwa Vidyapeetham, 641112, India"
    )
    raff.font.name = "Times New Roman"
    raff.font.size = Pt(8.2)
    raff.font.italic = True
    raff.font.color.rgb = BLACK
    mark_last(1)

    # Front-matter 2-column table: Left = ARTICLE INFO + Keywords | Right = ABSTRACT
    fm_tbl = doc.add_table(rows=1, cols=2)
    fm_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    fm_tbl.autofit = False
    set_table_fixed_width(fm_tbl, [1.96, 5.38])
    fm_tbl._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="none"/><w:bottom w:val="none"/>'
        f'  <w:left w:val="none"/><w:right w:val="none"/>'
        f'  <w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    ))
    c_left, c_right = fm_tbl.rows[0].cells
    set_cell_margins(c_left, top=40, bottom=60, left=0, right=140)
    set_cell_margins(c_right, top=40, bottom=60, left=140, right=0)
    set_cell_border(c_left, top=(6, "000000"), bottom=(6, "000000"))
    set_cell_border(c_right, top=(6, "000000"), bottom=(6, "000000"))

    # Left cell: A R T I C L E  I N F O + Keywords
    p_ai = c_left.paragraphs[0]
    p_ai.paragraph_format.space_before = Pt(0)
    p_ai.paragraph_format.space_after = Pt(4)
    p_ai._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="2" w:color="64748B"/></w:pBdr>'
    ))
    rai = p_ai.add_run("A R T I C L E   I N F O")
    rai.font.name = "Times New Roman"
    rai.font.size = Pt(7.6)
    rai.font.color.rgb = BLACK

    p_mh = c_left.add_paragraph()
    p_mh.paragraph_format.space_before = Pt(2)
    p_mh.paragraph_format.space_after = Pt(1.5)
    rmh = p_mh.add_run("Manuscript information:")
    rmh.font.name = "Times New Roman"
    rmh.font.size = Pt(7.4)
    rmh.font.italic = True
    rmh.font.color.rgb = BLACK

    for line in [
        "Draft version: December 2026",
        "Validation: 3,442 public UWB frames",
        "Reproducibility: Open-source Python",
        "and Three.js WebGL laboratory",
    ]:
        pl = c_left.add_paragraph()
        pl.paragraph_format.space_before = Pt(0)
        pl.paragraph_format.space_after = Pt(0.6)
        pl.paragraph_format.line_spacing = 1.05
        rl = pl.add_run(line)
        rl.font.name = "Times New Roman"
        rl.font.size = Pt(7.1)
        rl.font.color.rgb = MUTED

    p_kwh = c_left.add_paragraph()
    p_kwh.paragraph_format.space_before = Pt(8)
    p_kwh.paragraph_format.space_after = Pt(2)
    rkwh = p_kwh.add_run("Keywords:")
    rkwh.font.name = "Times New Roman"
    rkwh.font.size = Pt(7.4)
    rkwh.font.italic = True
    rkwh.font.color.rgb = BLACK

    for kw in [
        "Ultra-wideband (UWB)",
        "3D indoor localization",
        "Hybrid DE-PSO",
        "Vertical dilution of precision",
        "Non-line-of-sight (NLOS)",
        "Anchor placement optimization",
        "Physics-guided bias correction",
    ]:
        pk = c_left.add_paragraph()
        pk.paragraph_format.space_before = Pt(0)
        pk.paragraph_format.space_after = Pt(0.6)
        pk.paragraph_format.line_spacing = 1.05
        rk = pk.add_run(kw)
        rk.font.name = "Times New Roman"
        rk.font.size = Pt(7.1)
        rk.font.color.rgb = BLACK

    # Right cell: A B S T R A C T
    p_absh = c_right.paragraphs[0]
    p_absh.paragraph_format.space_before = Pt(0)
    p_absh.paragraph_format.space_after = Pt(4)
    p_absh._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="2" w:color="64748B"/></w:pBdr>'
    ))
    rabsh = p_absh.add_run("A B S T R A C T")
    rabsh.font.name = "Times New Roman"
    rabsh.font.size = Pt(7.6)
    rabsh.font.color.rgb = BLACK

    p_abs = c_right.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_abs.paragraph_format.space_before = Pt(2)
    p_abs.paragraph_format.space_after = Pt(0)
    p_abs.paragraph_format.line_spacing = 1.13
    append_rich_text(
        p_abs,
        "Accurate three-dimensional (3D) Ultra-Wideband (UWB) indoor localization breaks down in standard commercial "
        "and residential buildings because horizontal room footprints (10–17 m) greatly exceed ceiling height (fixed at "
        "9 ft = 2.7432 m). Mounting all anchors coplanar on the ceiling causes Vertical Dilution of Precision (VDOP) to "
        "explode—a geometric failure termed the Coplanar Ceiling Trap—while concrete pillars and metal racks inject "
        "positive Non-Line-of-Sight (NLOS) ranging biases. Existing placement studies rarely unify low-ceiling VDOP "
        "control, obstacle NLOS clearance, and wall-mounting feasibility, and frequently omit validation on public "
        "hardware logs. This paper introduces an integrated, zero-extra-hardware framework delivering three novelties: "
        "(1) an Adaptive Hybrid Differential Evolution–Particle Swarm Optimizer (A-DEPSO) with stagnation-triggered "
        "operator switching under strictly equal function-evaluation budgets (NFE = 720); (2) a Ceiling-Aware, "
        "Obstacle-NLOS, and Mounting-Feasible multi-objective fitness function (COF-GDOP) coupled with a quantitative "
        "vertical-stagger sweep (Δz ≥ 1.0 m); and (3) a Physics-Guided RBF-Ridge residual bias corrector trained purely "
        "on Stage-1 Nonlinear Least Squares (NLS) telemetry. Validated against 3,442 public Decawave MDEK1001 frames "
        "from two GitHub logs (AUVSL/UWB-Localization), our estimator matches real horizontal RMSE (0.195–0.200 m vs. "
        "0.211–0.213 m simulated) while reproducing coplanar VDOP collapse (51.66–111.86). Across three obstructed "
        "low-ceiling testbeds (Rooms A, B, and C; 5 seeds), A-DEPSO+COF-GDOP outperforms staggered corners by "
        "14.0–21.8% (Wilcoxon p ≤ 0.0014), standalone DE by 3.6–11.9%, and standalone PSO by 9.3–19.5%, cutting NLOS "
        "blockage from 45.8–58.5% down to 34.5–46.2% while keeping anchors wall-mountable. Finally, Stage-2 "
        "Physics-Guided correction cuts obstructed Room A 3D RMSE by 53.8–57.0% (0.692 m to 0.298 m, p < 0.0001) "
        "without adding barometers or IMUs.",
        font_size=8.2,
        color=BLACK,
    )
    mark_last(1)

    # Small spacer before Section 1 starts in 2 columns
    p_gap = doc.add_paragraph()
    p_gap.paragraph_format.space_before = Pt(2)
    p_gap.paragraph_format.space_after = Pt(2)
    mark_last(1)

    # =========================================================================
    # 1. INTRODUCTION (EXACT ADVISOR ORDER: STATISTICS -> EXISTING METHODS ->
    #    PROBLEMS IN EXISTING METHODS -> ENERGIZED PROPOSED SOLUTION ->
    #    MAIN HIGHLIGHTS -> ORGANIZATION — NO 1.1/1.2/1.3 SUBHEADINGS!)
    # =========================================================================
    add_h1("1. Introduction")

    # (a) STATISTICS FIRST (verified peer-reviewed & empirical numbers only!)
    add_para(
        "Modern life and industrial automation operate predominantly indoors: according to the U.S. EPA-sponsored "
        "National Human Activity Pattern Survey covering 9,386 respondents, humans spend approximately 87% of their "
        "time inside enclosed buildings and a further 6% inside vehicles, leaving only 7% outdoors [1]. Yet Global "
        "Navigation Satellite Systems (GNSS) suffer severe attenuation and complete blockage through concrete roofs "
        "and steel walls, leaving indoor environments blind to satellite positioning [2]. As autonomous mobile robots, "
        "warehouse forklifts, hospital asset trackers, and emergency-response teams demand real-time spatial awareness, "
        "Ultra-Wideband (UWB, IEEE 802.15.4a/z) Two-Way Ranging (TWR) has emerged as a leading active radio solution "
        "owing to its nanosecond-scale pulse width (>500 MHz bandwidth), delivering 5–19 cm Time-of-Flight (ToF) "
        "ranging precision compared to meter-level narrowband Wi-Fi and Bluetooth RSSI techniques [2], [3], [6]. "
        "However, real commercial rooms, offices, and corridors span 10–17 m horizontally beneath constrained ceilings "
        "fixed near 9 ft (2.7432 m)—creating aspect ratios exceeding 6:1. In real public Decawave MDEK1001 logs "
        "(3,442 frames from AUVSL/UWB-Localization [4]), ceiling-like coplanar anchor layouts maintain ~0.195–0.200 m "
        "horizontal accuracy yet explode vertically to 0.773–0.849 m Z-axis RMSE (VDOP = 51.66–111.86), while structural "
        "concrete pillars, metal racks, and partitions obstruct 45–59% of corner line-of-sight (LOS) rays and inject "
        "+0.30–0.60 m of positive Non-Line-of-Sight (NLOS) ranging bias [3], [14].",
        first_line_indent=0.0,
    )

    # (b) EXISTING METHODS
    add_para(
        "Over the past decade, researchers and system integrators have pursued four broad families of methods to "
        "address 3D indoor UWB positioning. First, deterministic geometric estimators pair closed-form Linear Least "
        "Squares (LLS) initialization with iterative Nonlinear Least Squares (NLS) refinement (such as Gauss-Newton, "
        "Levenberg-Marquardt, or Trust Region Reflective solvers) over manual corner, wall, or ceiling anchor grids "
        "[2], [5], [6]. Second, multi-sensor fusion approaches bolt barometric altimeters or dual BMP pressure sensors "
        "onto mobile UWB tags to stabilize vertical height directly [12], [13]. Third, population-based metaheuristic "
        "optimizers—most notably Differential Evolution (DE) [8], [17], Particle Swarm Optimization (PSO) [15], [19], "
        "and hybrid DE-PSO schemes designed primarily for 2D/DV-Hop wireless sensor networks [16], [18], [21]–[23]—"
        "search for optimal anchor or node coordinates without closed-form gradients. Fourth, machine-learning methods "
        "such as XGBoost [10], [14] leverage Channel Impulse Response (CIR) waveforms to classify NLOS links prior "
        "to range fusion.",
        first_line_indent=0.14,
    )

    # (c) PROBLEMS IN EXISTING METHODS
    add_para(
        "Despite strong individual advances, every existing class suffers critical limitations when deployed in real "
        "low-ceiling buildings. Standard manual ceiling-mounted grids collapse into the Coplanar Ceiling Trap, driving "
        "Vertical Dilution of Precision (VDOP) sharply upward and amplifying small ranging noise into decimeter-to-meter "
        "altitude errors [5], [12]. Adding single or dual barometers fixes Z-axis precision (±0.05 m) [13], but raises "
        "bill-of-materials cost, power draw, calibration effort, and drift under HVAC pressure fluctuations. Standalone "
        "metaheuristics face an acute exploration–exploitation dilemma in 24-dimensional (N = 8 anchor) search spaces: "
        "PSO converges rapidly yet traps prematurely inside suboptimal coplanar basins, whereas DE maintains diversity "
        "but expends excessive evaluations under fixed compute budgets [17], [19]. Worse still, open-room LOS-only "
        "optimization offers no statistically significant gain over simple staggered corner placement (Wilcoxon "
        "p = 0.1221), and existing placement formulations frequently ignore 3D obstacle NLOS blockage, permit "
        "un-cableable floating mid-air anchor coordinates, omit non-parametric statistical testing across multiple seeds, "
        "and rely on custom simulators never benchmarked against independent public UWB hardware datasets [4], [17].",
        first_line_indent=0.14,
    )

    # (d) PROPOSED SOLUTION — ENERGIZED, CONFIDENT, STRICTLY FACTUAL ("HYPE IT UP")
    add_para(
        "To decisively overcome all of these bottlenecks in a single, zero-extra-hardware software pipeline, this paper "
        "proposes a breakthrough Ceiling-Aware Adaptive Hybrid DE-PSO (A-DEPSO) anchor placement and Physics-Guided "
        "residual bias correction framework. Rather than buying extra barometers or accepting weak single-metaheuristic "
        "layouts, our framework attacks the low-ceiling 3D UWB problem simultaneously at both the geometric deployment "
        "stage and the post-estimation residual stage. At the core sits A-DEPSO—a stagnation-triggered, single-population "
        "hybrid optimizer that seamlessly shifts from early DE global exploration into late PSO local exploitation, "
        "automatically rescuing stalled populations under strictly identical evaluation budgets (NFE = 720). Guiding "
        "the search is our unified 5-term COF-GDOP objective, embedding exact vectorized 3D Ray-AABB slab-method "
        "NLOS obstruction clearance, low-ceiling VDOP control, worst-case P95 tail suppression, and perimeter "
        "wall-mounting feasibility so every proposed anchor is physically installable on real walls and columns. "
        "Finally, a leak-free, closed-form Stage-2 Physics-Guided RBF-Ridge corrector consumes purely Stage-1 NLS "
        "telemetry to crush remaining systematic NLOS and vertical biases by more than half—delivering dramatic, "
        "statistically proven gains (14.0–21.8% lower 3D RMSE than staggered corners at p ≤ 0.0014; 9.3–19.5% better "
        "than standalone PSO; 3.6–11.9% better than standalone DE; NLOS blockage cut from 45.8–58.5% down to "
        "34.5–46.2%; and 53.8–57.0% Stage-2 3D RMSE reduction from 0.692 m to 0.298 m at p < 0.0001) validated "
        "end-to-end on 3,442 real Decawave MDEK1001 frames inside an open-source Three.js WebGL laboratory [11].",
        first_line_indent=0.14,
    )

    add_para("The main highlights of this work are listed below.", first_line_indent=0.0, space_after=1.8)
    add_bullet(
        "Adaptive Hybrid DE-PSO (A-DEPSO) with equal-NFE parity:",
        "A true single-population hybrid combining PSO velocity exploitation with stagnation-triggered "
        "DE/current-to-best/1/bin rescue, decisively outperforming standalone PSO (9.3–19.5%) and DE (3.6–11.9%) "
        "at exactly NFE = 720 across three obstructed low-ceiling rooms.",
    )
    add_bullet(
        "COF-GDOP fitness and quantitative vertical-stagger rule:",
        "A unified 5-term objective integrating LOS-aware GDOP, VDOP, P95 worst-case tail, vectorized 3D Ray-AABB "
        "NLOS blockage, and wall-mounting feasibility—paired with an actionable stagger bound (Δz ≥ 1.0 m) that cuts "
        "VDOP by 87.6% and drops vertical RMSE to 0.060 m with zero barometers.",
    )
    add_bullet(
        "Zero-hardware Physics-Guided bias correction and public proof:",
        "A closed-form Stage-2 RBF-Ridge residual corrector slashing obstructed 3D RMSE by 53.8–57.0% (p < 0.0001), "
        "anchored by dual-log validation across 3,442 public Decawave MDEK1001 frames (AUVSL/UWB-Localization [4]).",
    )

    add_para(
        "The remainder of the paper is organized as follows: Related works covering classical UWB estimation, "
        "sensor fusion, ML NLOS mitigation, and hybrid DE-PSO optimization are reviewed in Section 2. Formal problem "
        "formulation and proof of the coplanar ceiling singularity are presented in Section 3. The proposed A-DEPSO, "
        "COF-GDOP, and Stage-2 Physics-Guided methodology is detailed in Section 4. Section 5 provides the simulation "
        "setup (all visuals and public datasets prior to results), benchmark comparisons, geometric/obstacle analyses, "
        "and overall summary. Finally, Section 6 concludes the work with deployment guidelines and future scope.",
        first_line_indent=0.14,
    )

    # =========================================================================
    # 2. RELATED WORKS (JESTECH HEADING)
    # =========================================================================
    add_h1("2. Related works")
    add_para(
        "Foundational surveys by Zafari et al. [2] and Anusha et al. [20] categorize indoor localization systems "
        "across device-based ranging (UWB, Wi-Fi, BLE, ultrasonic) and device-free radio-sensing architectures. "
        "Focusing specifically on Decawave DW1000/DWM1000 hardware, Delamare et al. [6] evaluated static and dynamic "
        "2D/3D industrial tracking against motion-capture ground truth, observing reliable decimeter horizontal accuracy "
        "(0.10–0.20 m) alongside amplified vertical sensitivity. Grasso et al. [7] examined UWB-TDoA self-calibration "
        "and cell error bounds across multi-anchor deployments, while Zhou et al. [5] investigated coplanar UWB "
        "base stations constrained by ceiling height, reporting 0.40–0.60 m 3D RMSE when elevation diversity is limited. "
        "To encourage reproducible benchmarking, Bregar [3] released an open nine-node DW1000 dataset across four indoor "
        "spaces confirming ranging noise floors of σ = 0.05–0.19 m, and the AUVSL Jackal repository [4] supplies "
        "public Decawave MDEK1001 logs alongside odometry ground truth.",
    )
    add_para(
        "To combat vertical instability under flat ceilings, Si et al. [12] tightly coupled UWB ranging with a "
        "barometer inside constrained iterative least squares, and Bao et al. [13] fused UWB with dual barometric "
        "pressure sensors inside an optimized Kalman filter to reach ±0.05 m altitude precision—though at the cost of "
        "extra tag hardware and sensitivity to HVAC pressure drift. In parallel, machine-learning NLOS mitigation "
        "using XGBoost [10] has proven highly effective on tabular waveform descriptors: Majeed et al. [14] reported "
        "strong multi-class NLOS channel identification on DW1000 Channel Impulse Response (CIR) features, surpassing "
        "SVM and MLP classifiers. Yet channel classification alone does not prevent poor physical anchor layouts.",
        first_line_indent=0.14,
    )
    add_para(
        "Because 3D anchor placement is NP-hard, non-convex, and permutation-symmetric, metaheuristic search dominates "
        "the deployment literature. Storn and Price [8] introduced Differential Evolution (DE), later applied by Pan "
        "et al. [17] to indoor UWB anchor placement using CRLB objectives; however, pure DE mutates via vector "
        "differences without velocity momentum and demands large evaluation budgets in 24D (N = 8 anchors). Conversely, "
        "Kennedy and Eberhart [15] introduced Particle Swarm Optimization (PSO), recently enhanced with Lévy flights "
        "by Wang et al. [19] for NLOS-aware UWB base-station layout; nevertheless, PSO loses diversity rapidly and "
        "stalls in multimodal coplanar local minima. Hybrid DE-PSO directly fuses both strengths: Zhang and Xie [16] "
        "pioneered DEPSO by embedding DE mutation inside PSO, and Pant et al. [18] formalized composite DE-PSO "
        "operators outperforming both standalone algorithms on continuous benchmarks. Applied to wireless sensor "
        "network (WSN) localization, Zhang et al. [21] (PSODE), Sujatha and Siddappa [22] (DWPSO+DE), and Han et al. "
        "[23] (DE with social learning) improved 2D/DV-Hop coordinate accuracy under noisy links. However, as "
        "summarized in Fig. 1 and Tables 1–2, prior hybrids solve unknown tag coordinates in synthetic WSN graphs—"
        "none apply stagnation-triggered adaptive DE-PSO to 3D low-ceiling UWB anchor placement with simultaneous "
        "VDOP control, Ray-AABB NLOS obstruction clearance, wall-mounting feasibility, Wilcoxon testing, and dual-log "
        "public dataset validation.",
        first_line_indent=0.14,
    )

    add_figure(
        "fig_taxonomy_tree.png",
        "Fig. 1.",
        "Taxonomy tree classifying 3D UWB indoor localization and anchor placement techniques (adapted from [20]). "
        "Dark shaded nodes denote the three core software-only novelties implemented in this paper.",
        width_in=6.75,
        full_width=True,
    )

    add_jestech_table(
        "Table 1",
        "Comprehensive literature survey comparison matrix (2019–2025) highlighting exact methodological gaps addressed by this work.",
        headers=["Study (Year)", "Category & Method", "Ceiling / Z / NLOS", "Extra HW?", "Stats / Public Data", "Gap Addressed by This Work"],
        rows=[
            ["Anusha et al. (2019) [20]", "DFL Taxonomy Survey", "2D RSSI / RF focus", "No", "Qualitative survey", "No 3D UWB geometry or anchor optimization"],
            ["Zafari et al. (2019) [2]", "Broad Localization Survey", "General indoor review", "Varies", "Survey benchmarks", "No executable optimizer or VDOP proof"],
            ["Delamare et al. (2020) [6]", "DW1000 2D/3D TWR", "Uniform static/dynamic", "No", "MoCap GT; no Wilcoxon", "No topology optimization or NLOS search"],
            ["Pan et al. (2022) [17]", "UWB Anchor Placement (DE)", "Indoor scenario-based", "No", "No AUVSL dual-log", "Standalone DE only; no PSO hybrid / Z-corr."],
            ["Zhou et al. (2022) [5]", "Coplanar UWB 3D ILS", "Coplanar ceiling focus", "No", "Custom mine/lab testbed", "No DE-PSO, no mount penalty, no ML Z-corr."],
            ["Grasso et al. (2022) [7]", "UWB-TDoA Calibration", "Multi-anchor TDoA", "No", "Custom TDoA arena", "No paired Wilcoxon or NLOS layout search"],
            ["Bregar (2023) [3]", "DW1000 Dataset (9 nodes)", "4 real indoor settings", "No", "Open Zenodo dataset", "Dataset only; no placement optimizer"],
            ["Si et al. (2023) [12]", "UWB + Barometer ILS", "Baro stabilizes Z-axis", "Yes (Baro)", "Custom altimetry", "Requires extra barometer sensor on tag"],
            ["Bao et al. (2024) [13]", "UWB + Dual Baro KF", "±0.05 m Z precision", "Yes (2×BMP)", "Custom fusion lab", "Higher tag HW cost & HVAC pressure drift"],
            ["Majeed et al. (2024) [14]", "XGBoost NLOS Classifier", "CIR multi-class NLOS", "No", "Classification metrics", "Classifies NLOS; does not optimize anchors"],
            ["Wang et al. (2025) [19]", "Lévy-PSO UWB Layout", "NLOS occlusion aware", "No", "No DE hybrid / no Z-corr.", "Single metaheuristic; no public dataset proof"],
            ["This Work (2026) [11]", "A-DEPSO + COF-GDOP + Stage-2", "H=2.74 m, VDOP, NLOS, Mount", "No", "Wilcoxon + 3,442 GitHub", "Unifies all 3 novelties with zero extra HW"],
        ],
        col_widths_in=[1.26, 1.32, 1.18, 0.62, 1.12, 1.84],
        note_text="Need: Maps representative prior works across all taxonomy branches to verify that none unify low-ceiling VDOP control, obstacle NLOS, wall-mounting feasibility, and Stage-2 residual correction with public hardware validation. PS alignment: Establishes the novelty gap behind PS-1 through PS-4.",
        font_size=6.6,
    )

    add_jestech_table(
        "Table 2",
        "Comparison of standalone DE, standalone PSO, and hybrid DE-PSO literature in continuous optimization and localization.",
        headers=["Paper (Year)", "Operator Combination", "Target Problem", "Adaptive / Equal-NFE?", "Difference vs. Our A-DEPSO"],
        rows=[
            ["Storn & Price (1997) [8]", "Standalone DE", "General continuous opt.", "Baseline DE", "No velocity exploitation; slower in 24D"],
            ["Kennedy & Eberhart (1995) [15]", "Standalone PSO", "General continuous opt.", "Baseline PSO", "Lacks mutation; traps in coplanar basins"],
            ["Zhang & Xie (2003) [16]", "DEPSO (PSO + DE op.)", "Function benchmarks", "Fixed operator", "Not formulated for 3D UWB/VDOP/NLOS"],
            ["Pant et al. (2008) [18]", "Hybrid DE-PSO", "Global math functions", "Composite operator", "No geometric singularity or mounting terms"],
            ["Zhang et al. (2015) [21]", "PSODE (DV-Hop)", "2D WSN unknown nodes", "No equal-NFE ablation", "Solves tag coords, not 3D anchor layout"],
            ["Sujatha & Siddappa (2017) [22]", "DWPSO + DE", "2D WSN node coords", "No Wilcoxon testing", "No ceiling trap, Ray-AABB, or public UWB"],
            ["Han et al. (2020) [23]", "DE + social learning", "2D/3D DV-Hop nodes", "Hop-based WSN", "Not range-based UWB anchor deployment"],
            ["Proposed A-DEPSO [N1+N2]", "PSO + DE/cur-to-best", "3D UWB anchors (24D)", "Yes (stagnation + NFE=720)", "Low-ceiling VDOP + NLOS + wall-mount + stats"],
        ],
        col_widths_in=[1.46, 1.24, 1.24, 1.28, 2.12],
        note_text="Need: Justifies combining DE and PSO from peer-reviewed literature and clarifies why our 3D anchor-deployment formulation differs from 2D/DV-Hop tag-localization hybrids. PS alignment: Directly motivates PS-2.",
        font_size=6.8,
    )

    # =========================================================================
    # 3. PROBLEM FORMULATION (JESTECH HEADING)
    # =========================================================================
    add_h1("3. Problem formulation")
    add_para(
        "To guarantee direct traceability from problem statement to measured results, we decompose the 3D low-ceiling "
        "UWB anchor deployment challenge into four quantitative sub-problems (PS-1 through PS-4), summarized in Table 3:"
    )
    add_bullet("PS-1 (Low-ceiling vertical collapse):", "Under fixed ceiling height H = 2.7432 m (9 ft), uniform ceiling-mounted anchors induce severe VDOP divergence and Z-axis error inflation, while the minimum vertical anchor stagger Δz eliminating this singularity without extra tag hardware remains unquantified.")
    add_bullet("PS-2 (Premature convergence vs. budget):", "In the non-convex, symmetric 3N-dimensional placement space, standalone PSO converges early into suboptimal basins while standalone DE expends higher evaluations under fixed compute budgets.")
    add_bullet("PS-3 (NLOS shadowing and installability):", "In obstacle-free LOS rooms, pure geometric optimization is statistically indistinguishable from staggered corners (Wilcoxon p = 0.1221). Yet real pillars and metal racks block 45–59% of corner rays, requiring joint control of GDOP, VDOP, P95 tail, NLOS clearance, and physical wall-mounting.")
    add_bullet("PS-4 (Residual bias and external validity):", "Optimized layouts still retain systematic NLOS and low-ceiling Z-axis biases, and custom web-based simulators require verification against independent public Decawave hardware logs.")

    add_jestech_table(
        "Table 3",
        "Mapping between formal problem statement clauses (PS-1 to PS-4), proposed novelties, and verification metrics.",
        headers=["Clause", "Core Challenge", "Proposed Solution / Novelty", "Success Metric", "Evidence Location"],
        rows=[
            ["PS-1", "Coplanar Ceiling Trap (Z error & VDOP spike)", "Vertical stagger sweep Δz + VDOP term in COF-GDOP [N2]", "VDOP drop & Z-RMSE vs. coplanar", "Sec. 5.3.1 (Table 11, Fig. 8)"],
            ["PS-2", "PSO premature trapping vs. DE slow convergence", "Adaptive Hybrid A-DEPSO (equal NFE = 720) [N1]", "Mean obj., speed, std dev (5 seeds)", "Sec. 5.2 (Table 9, Fig. 6)"],
            ["PS-3", "NLOS pillar blockage & floating anchors", "Ray-AABB NLOS + Wall-mount penalty in COF-GDOP [N2]", "NLOS %, Mount pen., RMSE, Wilcoxon p", "Sec. 5.2 (Tables 9–10, Fig. 7)"],
            ["PS-4", "Residual Z bias & simulator legitimacy", "Physics-Guided Corrector [N3] + 3,442 public frames", "Before/after RMSE, cross-log, XY match", "Sec. 5.2 & 5.4 (Tables 6, 14)"],
        ],
        col_widths_in=[0.52, 1.72, 2.18, 1.62, 1.30],
        note_text="Need: Connects every clause of the problem statement 1-to-1 to an implemented software novelty and measurable verification metric reported in Section 5.",
        font_size=6.8,
    )

    add_para(
        "Let M anchors reside at known coordinates a_i = [x_i, y_i, z_i]^T ∈ R^3 (i = 1, ..., M) and let the unknown tag "
        "lie at p = [x, y, z]^T inside room bounds [0, Lx] × [0, Ly] × [0, Lz]. The measured UWB range is modeled as:"
    )
    add_equation("range_model", full_width=True)
    add_para(
        "where b_i ≥ 0 is NLOS excess delay bias (zero under LOS) and ε_i ~ N(0, σ_i^2). Stage 1 constructs a linear "
        "system A p_0 = b by subtracting the first anchor's squared range equation from i = 2, ..., M and solves "
        "p_0 = A^+ b via SVD pseudo-inverse. Stage 2 refines p_0 via bounded Trust Region Reflective (TRF) nonlinear "
        "least squares:",
    )
    add_equation("nlls", full_width=True)
    add_para(
        "Linearizing range equations around p yields unit line-of-sight direction vectors and Jacobian H ∈ R^{M×3}. "
        "Under zero-mean i.i.d. Gaussian noise σ, the Fisher Information Matrix G and Cramér–Rao Lower Bound (CRLB) "
        "covariance satisfy:",
        first_line_indent=0.14,
    )
    add_equation("fisher", full_width=True)
    add_para("The geometric, horizontal, and vertical dilution-of-precision metrics follow directly from the diagonal of Q:")
    add_equation("dop", full_width=True)
    add_para(
        "Proof of Coplanar Ceiling Singularity: If all anchors share a uniform ceiling plane z_i = z_c, every unit "
        "direction vector reduces to:"
    )
    add_equation("unit_vec", full_width=True)
    add_para(
        "As the tag approaches the ceiling (z → z_c), u_{i,z} → 0 simultaneously across every anchor, driving "
        "G_33 = Σ u_{i,z}^2 → 0 and VDOP → ∞. Even near mid-height, all u_{i,z} carry identical sign, inflating "
        "vertical error variance and inducing reflection ambiguity across the ceiling plane.",
    )

    # =========================================================================
    # 4. PROPOSED APPROACH (JESTECH HEADING + 4.1 / 4.2)
    # =========================================================================
    add_h1("4. Proposed ceiling-aware hybrid DE-PSO (A-DEPSO) approach")

    add_h2("4.1. Vectorized ray-AABB NLOS model and COF-GDOP fitness")
    add_para(
        "To realistically model indoor obstructions (PS-3), concrete pillars, metal shelving racks, and partition walls "
        "are represented as 3D Axis-Aligned Bounding Boxes (AABBs) O_k = [x_min, x_max] × [y_min, y_max] × [z_min, z_max]. "
        "For each anchor–target segment r(t) = a_i + t(p − a_i), t ∈ [0, 1], a vectorized slab-intersection engine "
        "evaluates entry/exit intervals [t_min, t_max] simultaneously across all three axes (verified 200/200 identical "
        "to scalar slab checks). Whenever t_min ≤ t_max, the ray is marked NLOS, injecting material-specific excess delay "
        "bias (+0.45 m metal rack, +0.50 m partition, +0.55 m concrete pillar) and variance σ_nlos = 0.12–0.14 m."
    )
    add_para(
        "To solve PS-1 and PS-3 simultaneously, Novelty 2 replaces single-term GDOP optimization with a unified 5-term "
        "constrained COF-GDOP objective evaluated over obstacle-free 3D training targets {q_k}_{k=1}^{K}:",
        first_line_indent=0.14,
    )
    add_equation("cof_gdop", full_width=True)
    add_para(
        "DOP terms are evaluated solely on LOS-unblocked anchors whenever ≥ 4 LOS anchors remain (applying an explicit "
        "LOS-shortage penalty 1.8·max(0, 4 − M_LOS) otherwise). Φ_mount(A) measures mean excess anchor distance outside "
        "a 0.50 m perimeter wall-mounting band—pulling floating mid-air nodes onto physical walls and columns. Φ_sep(A) "
        "prevents clustering (< 1.0 m separation), and Φ_obs(A) forbids placement inside obstacles. Uniform weights "
        "across all rooms are λ_v = 0.65, λ_95 = 0.25, λ_nlos = 4.00, and λ_m = 0.50."
    )

    add_h2("4.2. Adaptive hybrid DE-PSO and physics-guided bias correction")
    add_para(
        "Novelty 1 (A-DEPSO) evolves a unified population of P = 20 particles in dimension D = 3N (24D for N = 8). Half "
        "of the initial population is vertically staggered between low and high tiers to prevent immediate coplanar "
        "collapse; the remaining half is uniform random. At iteration t ∈ {0, ..., T−1}, normalized progress ρ = t/(T−1) "
        "decays inertia w(t) = 0.90 − 0.50ρ and baseline DE mutation probability P_DE(t) = 0.65 − 0.30ρ—smoothly shifting "
        "from early DE exploration to late PSO local exploitation. When global-best progress stalls for ≥ 4 iterations, "
        "P_DE surges by +0.30 (capped at 0.90), scale F expands to [0.65, 1.0], and the worst 20% of particles undergo "
        "forced DE/current-to-best/1/bin rescue (Algorithm 1)."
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
        "Novelty 3 introduces a leak-free, closed-form Stage-2 RBF-enhanced Ridge residual corrector trained purely on "
        "Stage-1 physical telemetry x_f = [x_hat, y_hat, z_hat, GDOP, HDOP, VDOP, log(1+VDOP), VDOP/HDOP, d_mean, d_std, "
        "d_min, d_max, r_rms, r_max, r_mean, (n_NLOS)]—requiring zero extra barometers [12], [13]. Following z-score "
        "standardization fit strictly on training data, design matrix Φ = [1, X_s, exp(−γ||X_s − C||^2)] with K = 40–45 "
        "RBF centers gives:",
    )
    add_equation("ridge", full_width=True)
    add_para(
        "For statistical rigor, every metaheuristic executes under identical evaluation budgets (NFE = 720) across "
        "5 independent random seeds ({11, 22, 33, 44, 55}). Paired topology comparisons on identical held-out target sets "
        "use the two-sided Wilcoxon signed-rank test [9] (α = 0.05) and Cohen's d effect size = mean(Δe) / std(Δe).",
        first_line_indent=0.14,
    )

    # =========================================================================
    # 5. SIMULATION ANALYSIS (EXACT JESTECH HEADING + 5.1 / 5.2 / 5.3 / 5.4)
    # =========================================================================
    add_h1("5. Simulation analysis")

    # 5.1 Simulation setup (ALL setup visuals & dataset tables ABOVE results!)
    add_h2("5.1. Simulation setup")
    add_para(
        "All simulations, visual diagnostics, and paired statistical tests run inside our reproducible Python FastAPI "
        "and Three.js WebGL 3D Indoor Localization Laboratory [11]. Fig. 2 shows the interactive white-mode simulation "
        "dashboard displaying Room A, line-of-sight rays, anchor placement controls, and live 3D/Horizontal/Vertical "
        "telemetry, while Fig. 3 depicts the three standardized low-ceiling room architectures (ceiling strictly fixed "
        "at H = 9 ft = 2.7432 m). Tables 4 and 5 document all room obstacles, public GitHub hardware datasets, and "
        "equal-NFE solver hyperparameters prior to presenting results."
    )

    add_figure(
        "fig0_simulation_web_setup.png",
        "Fig. 2.",
        "Live interactive 3D WebGL Simulation Laboratory dashboard (white paper view) showing Room A "
        "(10 m × 10 m × 9 ft), line-of-sight rays, anchor controls, and real-time 3D/Horizontal/Vertical error and GDOP/VDOP metrics.",
        width_in=6.20,
        full_width=True,
        framed=True,
    )
    add_figure(
        "fig1_room_architectures_3d.png",
        "Fig. 3.",
        "Three standardized architectural room testbeds (Room A: 10×10 m, Room B: 16×11 m, Room C: 17×11 m) "
        "with ceiling height fixed at H = 9.0 ft (2.7432 m).",
        width_in=6.80,
        full_width=True,
    )

    add_jestech_table(
        "Table 4",
        "Architectural testbeds, obstacle layouts, and publicly available GitHub UWB benchmark datasets.",
        headers=["Environment / Dataset", "Dimensions (m)", "Obstacles / Anchor Setup", "Samples / Frames", "Noise / Bias Model"],
        rows=[
            ["Room A (Square Lab)", "10.0 × 10.0 × 2.7432", "2 concrete pillars + 1 central metal rack", "60 val (300/120 N3)", "σ=0.05; +0.45–0.55 m NLOS"],
            ["Room B (Rectangular Hall)", "16.0 × 11.0 × 2.7432", "2 columns + 2 warehouse metal racks", "60 val targets", "σ=0.05; +0.45–0.55 m NLOS"],
            ["Room C (Elongated Corridor)", "17.0 × 11.0 × 2.7432", "2 pillars + 2 partition walls (h=2.35 m)", "60 val targets", "σ=0.05; +0.50–0.55 m NLOS"],
            ["AUVSL complex_out.csv [4]", "x∈[-1.3, 2.7], y∈[-1.6, 2.1]", "4 coplanar Decawave anchors (z≈0.145 m)", "1,324 frames", "Bias −0.029 m; σ=0.187 m"],
            ["AUVSL long_out.csv [4]", "x∈[-3.0, 2.1], y∈[-2.2, 2.8]", "4 coplanar Decawave anchors (z≈0.145 m)", "2,118 frames", "Bias −0.062 m; σ=0.198 m"],
        ],
        col_widths_in=[1.52, 1.46, 1.88, 1.04, 1.44],
        note_text="Columns define environment span (Lx × Ly × Lz), obstruction/anchor geometry, frame/target count, and Gaussian/NLOS ranging noise. Pairs three occluded low-ceiling rooms (100–187 m^2) with 3,442 real Decawave MDEK1001 frames. PS alignment: External validity testbed for PS-3 and PS-4.",
        font_size=6.8,
    )

    add_jestech_table(
        "Table 5",
        "Experimental hyperparameters and equal-NFE metaheuristic fairness configuration.",
        headers=["Category", "Parameter & Value", "Engineering Justification"],
        rows=[
            ["Estimator", "LLS (SVD) + TRF NLLS (ftol=xtol=gtol=1e-7)", "Closed-form init + bounded physical refinement"],
            ["Optimizer Parity", "pop_size=20, max_iter=35, exact NFE=720/run", "Eliminates compute-budget bias across DE, PSO, A-DEPSO"],
            ["Multi-Seed Rigor", "5 seeds: {11, 22, 33, 44, 55}; α=0.05 Wilcoxon", "Quantifies seed variance & statistical significance"],
            ["A-DEPSO Schedule", "w: 0.90→0.40, p_de: 0.65→0.35 (+0.30 stall≥4)", "Early DE exploration → late PSO local exploitation"],
            ["COF-GDOP Weights", "λ_v=0.65, λ_95=0.25, λ_nlos=4.00, λ_m=0.50", "Balances NLOS clearance, Z stability, wall-mounting"],
            ["Stage-2 Corrector", "RBF centers K=40–45, γ=0.05–0.06, ridge α=2–5", "Prevents overfitting; zero external ML bloat"],
        ],
        col_widths_in=[1.30, 2.94, 3.10],
        note_text="Exact settings used in scripts/run_novelty_experiments.py. Strictly equal NFE = 720 ensures observed gains come solely from algorithmic/objective quality (PS-2, PS-3).",
        font_size=6.9,
    )

    # 5.2 Comparison of the model with benchmark methods
    add_h2("5.2. Comparison of the model with benchmark methods")
    add_para(
        "To verify external physical legitimacy before evaluating optimization novelties, Table 6 and Fig. 4(a) "
        "benchmark our estimator directly against 3,442 synchronized frames spanning both public Decawave MDEK1001 "
        "logs from AUVSL/UWB-Localization [4]. Matching identical anchors and empirical ranging standard deviation σ, "
        "our simulator reproduces horizontal RMSE within 1.3–1.6 cm (0.195–0.200 m public vs. 0.211–0.213 m simulated) "
        "and mirrors severe coplanar vertical blow-up (VDOP = 51.7–111.9, Z RMSE = 0.773–0.849 m)."
    )

    add_jestech_table(
        "Table 6",
        "Validation of 3D estimator and simulator against dual public GitHub UWB logs (AUVSL/UWB-Localization [4]).",
        headers=["Dataset / Source", "Frames (σ)", "3D Mean", "3D RMSE", "P95 3D", "XY RMSE", "Z RMSE", "GDOP / VDOP"],
        rows=[
            ["complex_out.csv (Public [4])", "1,324 (0.187 m)", f"{lc['public_metrics']['mean_3d_m']:.4f}", f"{lc['public_metrics']['rmse_3d_m']:.4f}", f"{lc['public_metrics']['p95_3d_m']:.4f}", f"{lc['public_metrics']['rmse_xy_m']:.4f}", f"{lc['public_metrics']['rmse_z_m']:.4f}", f"{lc['public_metrics']['mean_gdop']:.1f} / {lc['public_metrics']['mean_vdop']:.1f}"],
            ["Simulator Matched (complex)", "1,324 (0.187 m)", f"{lc['sim_matched_metrics']['mean_3d_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_3d_m']:.4f}", f"{lc['sim_matched_metrics']['p95_3d_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_xy_m']:.4f}", f"{lc['sim_matched_metrics']['rmse_z_m']:.4f}", "Matched"],
            ["long_out.csv (Public [4])", "2,118 (0.198 m)", f"{ll['public_metrics']['mean_3d_m']:.4f}", f"{ll['public_metrics']['rmse_3d_m']:.4f}", f"{ll['public_metrics']['p95_3d_m']:.4f}", f"{ll['public_metrics']['rmse_xy_m']:.4f}", f"{ll['public_metrics']['rmse_z_m']:.4f}", f"{ll['public_metrics']['mean_gdop']:.1f} / {ll['public_metrics']['mean_vdop']:.1f}"],
            ["Simulator Matched (long)", "2,118 (0.198 m)", f"{ll['sim_matched_metrics']['mean_3d_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_3d_m']:.4f}", f"{ll['sim_matched_metrics']['p95_3d_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_xy_m']:.4f}", f"{ll['sim_matched_metrics']['rmse_z_m']:.4f}", "Matched"],
        ],
        col_widths_in=[1.68, 1.08, 0.72, 0.72, 0.70, 0.72, 0.72, 1.00],
        note_text="All errors in metres. Benchmark: Consistent with DW1000 studies [5], [6] (XY RMSE ≈ 0.15–0.20 m; coplanar 3D RMSE = 0.40–0.87 m). PS alignment: Proves PS-4 external validity and independently confirms PS-1 VDOP collapse.",
        font_size=6.8,
    )

    add_figure(
        "fig_public_validation_corrector.png",
        "Fig. 4.",
        "(a) Dual-log validation across 3,442 public AUVSL/UWB-Localization frames [4] showing matched XY RMSE and "
        "coplanar Z blow-up; (b) Stage-2 Physics-Guided residual bias correction on cross-trajectory public logs and obstructed Room A.",
        width_in=6.75,
        full_width=True,
    )

    # Open-room baseline benchmark (Tables 7 & 8 + Fig. 5)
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
        "Open-room anchor placement strategy benchmark (Room A: 10×10×2.74 m, N = 8, σ = 0.05 m, LOS only).",
        headers=["Strategy Topology", "Mean", "Median", "RMSE", "P95", "Max", "GDOP", "VDOP", "95% CI (RMSE)"],
        rows=sb_rows,
        col_widths_in=[2.14, 0.56, 0.56, 0.56, 0.56, 0.56, 0.62, 0.62, 1.16],
        note_text="All errors in metres over 40 stratified targets; 95% CI from B = 1,000 bootstrap resamples. Conclusion: Geometry dominates anchor count (staggered Corner 0.075 m vs. Collinear 3.912 m). Benchmark: Outperforms uniform-ceiling DW1000 baselines (0.20–0.30 m [5], [6]).",
        font_size=6.7,
    )
    add_figure(
        "fig2_strategy_benchmark_barchart.png",
        "Fig. 5.",
        "Open-room 3D RMSE and P95 positioning errors across nine anchor topologies in Rooms A and B (N = 8, LOS only).",
        width_in=6.75,
        full_width=True,
    )

    pt_a = cache["paired_tests"]["room_a"]
    pt_rows = []
    for p in pt_a:
        sig = "Yes" if p["wilcoxon_pvalue"] < 0.05 else "No"
        verd = "Stat. Equivalent" if p["wilcoxon_pvalue"] >= 0.05 else ("Inferior" if p["mean_difference_m"] > 0 else "Superior")
        pt_rows.append([
            p["candidate_name"], f"{p['mean_difference_m']:+.4f}", f"{p['percentage_change']:+.1f}%",
            f"{p['wilcoxon_statistic']:.1f}", f"{p['wilcoxon_pvalue']:.4f}", f"{p['cohens_d']:+.2f}", sig, verd,
        ])
    add_jestech_table(
        "Table 8",
        "Open-room paired Wilcoxon signed-rank tests versus staggered corner baseline (Room A, LOS only).",
        headers=["Candidate Strategy", "Mean Diff (m)", "% Change", "W", "p-value", "Cohen's d", "p<0.05?", "Verdict"],
        rows=pt_rows,
        col_widths_in=[2.12, 0.86, 0.72, 0.56, 0.68, 0.68, 0.58, 1.14],
        note_text="Negative Mean Diff indicates improvement over corners [9]. Conclusion: Under empty LOS rooms, DE vs. Corners is statistically equivalent (p = 0.1221, d = −0.20), proving why realistic NLOS obstacles must be modeled (PS-3).",
        font_size=6.7,
    )

    # Equal-NFE obstructed Rooms A/B/C benchmark (Tables 9 & 10 + Figs. 6 & 7)
    t9_rows = []
    for rkey, rlbl in [("room_a", "Room A"), ("room_b", "Room B"), ("room_c", "Room C")]:
        rb = nov["room_benchmarks_nlos"][rkey]
        t9_rows.append([f"{rlbl}: Coplanar Ceiling", "—", f"{rb['coplanar_ceiling']['rmse_3d']:.3f}", f"{rb['coplanar_ceiling']['p95_3d']:.3f}", f"{rb['coplanar_ceiling']['rmse_xy']:.3f}", f"{rb['coplanar_ceiling']['rmse_z']:.3f}", f"{rb['coplanar_ceiling']['mean_gdop']:.2f}/{rb['coplanar_ceiling']['mean_vdop']:.2f}", f"{rb['coplanar_ceiling']['nlos_blocked_pct']:.1f}%", f"{rb['coplanar_ceiling']['mount_penalty_m']:.3f}"])
        t9_rows.append([f"{rlbl}: Corner Staggered", "—", f"{rb['corner_staggered']['rmse_3d']:.3f}", f"{rb['corner_staggered']['p95_3d']:.3f}", f"{rb['corner_staggered']['rmse_xy']:.3f}", f"{rb['corner_staggered']['rmse_z']:.3f}", f"{rb['corner_staggered']['mean_gdop']:.2f}/{rb['corner_staggered']['mean_vdop']:.2f}", f"{rb['corner_staggered']['nlos_blocked_pct']:.1f}%", f"{rb['corner_staggered']['mount_penalty_m']:.3f}"])
        for skey, slbl in [("de_gdop", "Standalone DE (GDOP)"), ("pso_gdop", "Standalone PSO (GDOP)"), ("depso_gdop", "A-DEPSO (GDOP) [N1]"), ("depso_cof", "A-DEPSO+COF [N1+N2]*")]:
            s = rb[skey]
            t9_rows.append([f"{rlbl}: {slbl}", "720", f"{s['rmse_3d_mean']:.3f}±{s['rmse_3d_std']:.2f}", f"{s['p95_3d']:.3f}", f"{s['rmse_xy']:.3f}", f"{s['rmse_z']:.3f}", f"{s['mean_gdop']:.2f}/{s['mean_vdop']:.2f}", f"{s['nlos_blocked_pct']:.1f}%", f"{s['mount_penalty_m']:.3f}"])

    add_jestech_table(
        "Table 9",
        "Equal-NFE metaheuristic benchmark across obstructed Rooms A, B, and C (5 seeds, NFE = 720, N = 8).",
        headers=["Room & Method", "NFE", "3D RMSE (m)", "P95", "XY", "Z", "GDOP/VDOP", "NLOS %", "Mount (m)"],
        rows=t9_rows,
        col_widths_in=[1.84, 0.44, 0.96, 0.56, 0.56, 0.56, 0.92, 0.72, 0.78],
        note_text="*Full proposed method. Mount (m): mean distance outside the 0.50 m wall-mounting band. Conclusion: A-DEPSO+COF-GDOP attains lowest 3D RMSE and NLOS blockage among all wall-mountable layouts (0.618, 0.793, 0.857 m; NLOS cut from 45.8–58.5% to 34.5–46.2%; Mount = 0.000–0.131 m). Coplanar Ceiling floats above racks (Mount = 0.588–0.662 m) with severe VDOP (11.55 in Room B, 7× worse than proposed). Benchmark: Beats DE [17] by 3.6–11.9% and PSO [19] by 9.3–19.5% at equal NFE. PS alignment: Proves PS-2 and PS-3.",
        font_size=6.5,
    )
    add_figure(
        "fig_depso_convergence.png",
        "Fig. 6.",
        "Equal-NFE objective convergence curves (5-seed average, NFE = 720) comparing Standalone DE, Standalone PSO, "
        "and Hybrid A-DEPSO across Rooms A, B, and C.",
        width_in=6.80,
        full_width=True,
    )
    add_figure(
        "fig_nlos_floorplan_comparison.png",
        "Fig. 7.",
        "Obstructed Room A floorplan comparing (a) Staggered Corner baseline (NLOS = 45.8%, RMSE = 0.790 m) versus "
        "(b) Proposed A-DEPSO+COF-GDOP (wall-mounted anchors steering around pillars and rack: NLOS = 34.5%, RMSE = 0.618 m).",
        width_in=6.70,
        full_width=True,
    )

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
    add_jestech_table(
        "Table 10",
        "Paired Wilcoxon signed-rank tests for A-DEPSO+COF-GDOP versus baselines across obstructed Rooms A, B, and C.",
        headers=["Comparison (A-DEPSO+COF vs.)", "Mean Diff (m)", "% Change", "W", "p-value", "Cohen's d", "Sig.?"],
        rows=t10_rows,
        col_widths_in=[2.34, 0.92, 0.80, 0.72, 0.90, 0.92, 0.74],
        note_text="Two-sided paired Wilcoxon test (α = 0.05, 5-seed paired error vector, T = 60 targets) [9]. Conclusion: Significantly beats Corners (p ≤ 0.0014, −17.8% to −21.9%), PSO (p ≤ 0.0027), and GDOP-only A-DEPSO (p ≤ 0.0035) in all rooms, and beats DE in Rooms B (p = 0.0067) and C (p = 0.0004). Reverses open-room p = 0.1221 stalemate (PS-2, PS-3).",
        font_size=6.7,
    )

    # 5.3 Analysis based on anchor geometry and obstacles
    add_h2("5.3. Analysis based on anchor geometry and obstacles")
    add_h2("5.3.1. Vertical stagger threshold and ceiling trap analysis")
    add_para(
        "Table 11 and Fig. 8 sweep vertical separation Δz = z_high − z_low from 0.00 m (coplanar ceiling) to 2.24 m "
        "(full floor-to-ceiling stagger). At Δz = 0.00 m, VDOP spikes to 12.16; at shallow stagger Δz = 0.25 m, "
        "ranging noise pushes estimates off the ceiling plane producing 0.599 m Z RMSE. Raising Δz to 1.00 m drops "
        "VDOP to 2.26 (Z RMSE = 0.114 m), while full stagger Δz = 2.24 m achieves VDOP = 1.51 (−87.6%) and 0.060 m "
        "Z RMSE—rivaling dual-barometer altimetry (±0.05 m [13]) with zero extra hardware."
    )
    st_rows = [
        [f"{r['delta_z_m']:.2f}", f"{r['z_low_m']:.2f} / {r['z_high_m']:.2f}", f"{r['rmse_3d_m']:.4f}", f"{r['rmse_xy_m']:.4f}", f"{r['rmse_z_m']:.4f}", f"{r['mean_gdop']:.2f}", f"{r['mean_vdop']:.2f}"]
        for r in nov["vertical_stagger_sweep"]
    ]
    add_jestech_table(
        "Table 11",
        "Vertical anchor stagger threshold sweep (Room A, H = 2.7432 m, N = 8, σ = 0.05 m, 60 targets).",
        headers=["Δz (m)", "z_low / z_high (m)", "3D RMSE", "XY RMSE", "Z RMSE", "GDOP", "VDOP"],
        rows=st_rows,
        col_widths_in=[0.88, 1.38, 1.04, 1.04, 1.04, 0.98, 0.98],
        note_text="Columns show vertical tier separation, installed heights, RMSE decomposition (m), and DOP factors. Conclusion: Establishes actionable installer rule Δz ≥ 1.0 m (PS-1) without barometers.",
        font_size=6.8,
    )
    add_figure(
        "fig_vertical_stagger_vdop.png",
        "Fig. 8.",
        "Vertical anchor stagger Δz versus horizontal/vertical RMSE and mean VDOP in Room A (H = 2.7432 m).",
        width_in=6.15,
        full_width=True,
    )

    add_h2("5.3.2. Anchor densification scaling and fault tolerance")
    add_para(
        "Table 12 and Fig. 9 quantify anchor-count scaling strictly for staggered Corner-Based placement across "
        "Rooms A, B, and C (N = 4, 5, 6, 8), while Table 13 and Fig. 10 assess leave-one-out single-node outage "
        "resilience (N = 8 → 7)."
    )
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
        "Table 12",
        "Anchor network densification scaling strictly for staggered Corner-Based placement (Rooms A, B, C; σ = 0.05 m).",
        headers=["Room", "Anchors", "Mean (m)", "RMSE (m)", "P95 (m)", "GDOP", "ΔRMSE vs. Prev"],
        rows=as_rows,
        col_widths_in=[0.88, 0.80, 0.90, 0.90, 0.90, 0.86, 2.10],
        note_text="Filtered strictly to Corner-Based Placement (40 targets). Scaling N=5→6 cuts Room B RMSE by 19.9% (0.146→0.117 m) and Room C by 31.8% (0.176→0.120 m); gains taper toward 1/√N returns beyond N=6–8, matching DW1000 deployment guidance [3], [7].",
        font_size=6.8,
    )
    add_figure(
        "fig4_anchor_count_elbow.png",
        "Fig. 9.",
        "Anchor network densification elbow curve across N = 4, 5, 6, 8 anchors: (a) Corner-Based 3D RMSE vs. theoretical 1/√N decay; (b) P95 error in Room B.",
        width_in=6.75,
        full_width=True,
    )

    ab_rows = [
        [f"Omit Anchor A{it['removed_anchor_idx'] + 1}", f"{it['new_rmse']:.4f}", f"{it['delta_rmse']:+.4f}", f"{it['new_gdop']:.2f}", f"{it['impact_level']}"]
        for it in cache["ablation"]["ablations"][:4]
    ]
    add_jestech_table(
        "Table 13",
        "Leave-one-out single-node fault tolerance / ablation (Room A, staggered corners N = 8 → 7).",
        headers=["Ablation Case", "New RMSE (m)", "ΔRMSE (m)", "New GDOP", "Impact Level"],
        rows=ab_rows,
        col_widths_in=[1.72, 1.38, 1.38, 1.24, 1.62],
        note_text="Intact 8-anchor baseline RMSE = 0.0749 m. Losing any single anchor raises RMSE by ≤0.032 m (preserving sub-11 cm accuracy), whereas N=4→3 causes complete 3D outage (PS-3 reliability).",
        font_size=6.8,
    )
    add_figure(
        "fig8_ablation_and_sensitivity.png",
        "Fig. 10.",
        "(a) Leave-one-out anchor ablation impact (N = 8 → 7); (b) coordinate perturbation sensitivity gradients ∂RMSE/∂a_i in Room A.",
        width_in=6.75,
        full_width=True,
    )

    # 5.4 Overall summary
    add_h2("5.4. Overall summary")
    add_para(
        "Table 14 evaluates Stage-2 Physics-Guided residual bias correction (Novelty 3) on strictly unseen held-out "
        "data—slashing obstructed Room A 3D RMSE by 53.8–57.0% (A-DEPSO+COF: 0.6917 → 0.2975 m, p < 0.0001) and "
        "recovering near-zero Z error across the planar AUVSL ground-robot trajectories. Table 15 consolidates "
        "end-to-end verified achievements against PS-1 through PS-4."
    )
    c_rows = [
        ["AUVSL: complex → long [4] (Z)", f"{t_cl['stage1_rmse_z_m']:.4f}", f"{t_cl['corrected_rmse_z_m']:.4f}", f"{t_cl['wilcoxon_z']['pct_change']:+.1f}%", f"{t_cl['wilcoxon_z']['wilcoxon_p']:.5f}", "Cross-trajectory real log*"],
        ["AUVSL: long → complex [4] (Z)", f"{t_lc['stage1_rmse_z_m']:.4f}", f"{t_lc['corrected_rmse_z_m']:.4f}", f"{t_lc['wilcoxon_z']['pct_change']:+.1f}%", f"{t_lc['wilcoxon_z']['wilcoxon_p']:.5f}", "Cross-trajectory real log*"],
        ["Room A NLOS: Coplanar (3D)", f"{cr_a['coplanar_ceiling']['stage1_rmse_3d']:.4f}", f"{cr_a['coplanar_ceiling']['stage2_rmse_3d']:.4f}", f"{cr_a['coplanar_ceiling']['wilcoxon_3d']['pct_change']:+.1f}%", f"{cr_a['coplanar_ceiling']['wilcoxon_3d']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
        ["Room A NLOS: Coplanar (Z)", f"{cr_a['coplanar_ceiling']['stage1_rmse_z']:.4f}", f"{cr_a['coplanar_ceiling']['stage2_rmse_z']:.4f}", f"{cr_a['coplanar_ceiling']['wilcoxon_z']['pct_change']:+.1f}%", f"{cr_a['coplanar_ceiling']['wilcoxon_z']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
        ["Room A NLOS: Corner (3D)", f"{cr_a['corner_staggered']['stage1_rmse_3d']:.4f}", f"{cr_a['corner_staggered']['stage2_rmse_3d']:.4f}", f"{cr_a['corner_staggered']['wilcoxon_3d']['pct_change']:+.1f}%", f"{cr_a['corner_staggered']['wilcoxon_3d']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
        ["Room A NLOS: A-DEPSO+COF (3D)", f"{cr_a['depso_cof']['stage1_rmse_3d']:.4f}", f"{cr_a['depso_cof']['stage2_rmse_3d']:.4f}", f"{cr_a['depso_cof']['wilcoxon_3d']['pct_change']:+.1f}%", f"{cr_a['depso_cof']['wilcoxon_3d']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
        ["Room A NLOS: A-DEPSO+COF (Z)", f"{cr_a['depso_cof']['stage1_rmse_z']:.4f}", f"{cr_a['depso_cof']['stage2_rmse_z']:.4f}", f"{cr_a['depso_cof']['wilcoxon_z']['pct_change']:+.1f}%", f"{cr_a['depso_cof']['wilcoxon_z']['wilcoxon_p']:.5f}", "120 unseen 3D targets"],
    ]
    add_jestech_table(
        "Table 14",
        "Stage-1 NLLS versus Stage-2 Physics-Guided residual bias corrector (zero extra hardware).",
        headers=["Scenario & Metric", "Stage-1 (m)", "Stage-2 (m)", "% Δ Mean", "Wilcoxon p", "Evaluation Split"],
        rows=c_rows,
        col_widths_in=[2.14, 0.88, 0.88, 0.78, 0.90, 1.76],
        note_text="*Caveat: AUVSL Jackal is a planar ground robot (nearly constant tag height z); <0.01 m corrected Z RMSE reflects planar-height recovery rather than arbitrary-3D generalization. On full 3D obstructed Room A targets (0.25–2.50 m height), Stage-2 slashes 3D RMSE by 53.8–57.0% (p < 0.0001). Complements CIR-based XGBoost NLOS classifiers [10], [14] (PS-4).",
        font_size=6.7,
    )

    add_jestech_table(
        "Table 15",
        "Master end-to-end verification matrix mapping Problem Statement clauses to verified quantitative achievements.",
        headers=["Clause", "Before (Baseline Failure)", "After (Proposed Framework)", "Verified Achievement"],
        rows=[
            ["PS-1", "Coplanar VDOP = 12.16 (sim), 51.7–111.9 (AUVSL)", "Stagger Δz ≥ 1.0–2.24 m (VDOP = 1.51–2.26)", "−87.6% VDOP; Z RMSE = 0.060 m (no barometer)"],
            ["PS-2", "PSO stalls early; DE slower in 24D", "Adaptive Hybrid A-DEPSO (equal NFE = 720)", "Beats PSO by 9.3–19.5% (p ≤ 0.0027) in all 3 rooms"],
            ["PS-3", "Empty-room p=0.1221; Corner NLOS 45.8–58.5%", "A-DEPSO+COF-GDOP (mountable + NLOS)", "−14.0 to −21.8% RMSE vs. Corner (p ≤ 0.0014); NLOS −8 to −12 pp"],
            ["PS-4", "Obstructed 3D RMSE = 0.692 m; unverified sim", "Stage-2 Corrector + 3,442 GitHub frames", "−57.0% 3D RMSE (0.692→0.298 m, p<0.0001); XY matched ~1.5 cm"],
        ],
        col_widths_in=[0.56, 2.18, 2.10, 2.50],
        note_text="End-to-end proof confirming every clause of the Problem Statement is quantitatively, reproducibly, and statistically resolved without extra tag sensors.",
        font_size=6.7,
    )

    # =========================================================================
    # 6. CONCLUSION AND FUTURE SCOPE (JESTECH HEADING — NO CONTRIBUTORS)
    # =========================================================================
    add_h1("6. Conclusion and future scope")
    add_para(
        "This study resolved four interrelated bottlenecks limiting real-world 3D Ultra-Wideband indoor localization "
        "in low-ceiling (H = 2.7432 m / 9 ft), obstructed facilities without adding barometer or IMU hardware to tags. "
        "First (PS-1), theoretical derivation and 3,442 public Decawave frames [4] confirmed severe coplanar VDOP "
        "divergence (51.66–111.86; Z RMSE = 0.773–0.849 m), while our stagger sweep delivered an actionable rule: "
        "staggering alternating anchors by Δz ≥ 1.0 m drops VDOP to 2.26, and full staggering (Δz = 2.24 m) cuts VDOP "
        "by 87.6% (1.51) and Z RMSE to 0.060 m. Second (PS-2), equal-NFE (720) 5-seed benchmarks demonstrated why "
        "combining DE and PSO outperforms standalone heuristics: stagnation-triggered A-DEPSO paired with COF-GDOP "
        "surpassed PSO by 9.3–19.5% (p ≤ 0.0027) across all three rooms and DE by 3.6–11.9% (p ≤ 0.0067 in Rooms B "
        "and C). Third (PS-3), adding vectorized 3D Ray-AABB NLOS obstruction clearance and wall-mounting feasibility "
        "broke the empty-room equivalence stalemate (p = 0.1221), lowering 3D RMSE by 14.0–21.8% versus staggered "
        "corners (p ≤ 0.0014) while cutting NLOS blockage from 45.8–58.5% down to 34.5–46.2% and keeping anchors "
        "mountable (0.000–0.131 m penalty). Fourth (PS-4), our Stage-1 estimator matched dual public GitHub logs "
        "within 1.3–1.6 cm horizontally, and the leak-free Stage-2 RBF-Ridge residual corrector cut obstructed Room A 3D "
        "RMSE by 53.8–57.0% (0.6917 → 0.2975 m; Z RMSE 0.5959 → 0.2573 m, p < 0.0001)."
    )
    add_para(
        "Practically, engineers deploying UWB in open low-ceiling rooms should adopt staggered corners (N = 6–8, "
        "Δz ≥ 1.0 m) for near-optimal accuracy and single-node fault tolerance (≤0.032 m degradation under outage). "
        "In cluttered warehouses or labs containing pillars and racks, deploying A-DEPSO+COF-GDOP alongside Stage-2 "
        "bias correction roughly halves residual NLOS error with zero extra tag hardware.",
        first_line_indent=0.14,
    )
    add_para(
        "Three limitations define clear future directions: (1) extending hardware validation beyond the planar "
        "AUVSL Jackal robot to arbitrary-height 3D trajectories such as Bregar's DW1000 dataset [3]; (2) expanding "
        "static AABB obstacles to dynamic human shadowing and curved metallic multipath reflections; and (3) "
        "benchmarking Stage-2 RBF-Ridge against XGBoost [10], [14] and gradient-boosted ensembles whenever raw "
        "Channel Impulse Response (CIR) waveforms are logged.",
        first_line_indent=0.14,
    )

    # =========================================================================
    # REFERENCES (23 VERIFIED CITATIONS, JESTECH FORMAT, BLUE CLICKABLE DOIs)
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
        p.paragraph_format.space_after = Pt(1.1)
        p.paragraph_format.line_spacing = 1.03
        add_hyperlink_styled_ref(p, ref, font_size=7.05)
        mark_last(2)

    # =========================================================================
    # APPLY CONTINUOUS 1-COL / 2-COL SECTION BREAKS EXACTLY AT TRANSITIONS
    # =========================================================================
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

    n_breaks = sum(1 for i in range(len(col_tags) - 1) if col_tags[i] != col_tags[i + 1])
    print(f"Saved JESTECH 2-col DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size} bytes, {n_breaks} section transitions)")


if __name__ == "__main__":
    build_jestech_paper()
