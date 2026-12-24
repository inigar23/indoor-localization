"""
Converts Indoor_Localization_SingleColumn_Paper.docx into a true 2-column
Defence Science Journal (DSJ) style manuscript:
  - 1-column Title / Authors / Affiliation / Abstract / Keywords (Page 1 top)
  - 2-column body prose, bullets, equations, References & Contributors (gutter = 0.24 in)
  - Automatic 1-column full-width continuous breaks around wide tables & wide figures
    (with their captions kept together) so zero tables wrap awkwardly or look squished.
  - DSJ-matching compact academic typography (8.6 pt body in 2-col, crisp 3-line tables).
"""

import copy
import shutil
from pathlib import Path

import docx
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

REPO_ROOT = Path(r"C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization")
SRC_DOCX = REPO_ROOT / "Indoor_Localization_SingleColumn_Paper.docx"
OUT_DOCX = REPO_ROOT / "Indoor_Localization_DSJ_2Column_Paper.docx"
DESKTOP_DOCX = Path(r"C:\Users\Ragini V S\OneDrive\Desktop\Indoor_Localization_DSJ_2Column_Paper.docx")
DOWNLOADS_DOCX = Path(r"C:\Users\Ragini V S\Downloads\Indoor_Localization_DSJ_2Column_Paper.docx")


def make_sect_pr(n_cols: int, base_sect_pr, continuous: bool = True):
    """Clone base section properties and configure column count + continuous break."""
    sp = copy.deepcopy(base_sect_pr)
    # Remove any existing type or cols elements
    for tag in ("w:type", "w:cols"):
        old = sp.find(qn(tag))
        if old is not None:
            sp.remove(old)

    if continuous:
        t = OxmlElement("w:type")
        t.set(qn("w:val"), "continuous")
        sp.insert(0, t)

    cols = OxmlElement("w:cols")
    cols.set(qn("w:num"), str(n_cols))
    if n_cols == 2:
        cols.set(qn("w:space"), "340")  # ~0.24 inch gutter between columns
        cols.set(qn("w:equalWidth"), "1")
    sp.append(cols)
    return sp


def insert_section_break_after(elem, n_cols_ending: int, base_sect_pr, continuous: bool = True):
    """Insert an empty paragraph carrying sectPr immediately after elem (ending a section with n_cols_ending)."""
    p = OxmlElement("w:p")
    pPr = OxmlElement("w:pPr")
    pPr.append(make_sect_pr(n_cols_ending, base_sect_pr, continuous=continuous))
    # Tiny zero-height spacer so continuous break adds zero visual gap
    spacing = parse_xml(f'<w:spacing {nsdecls("w")} w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>')
    pPr.append(spacing)
    p.append(pPr)
    elem.addnext(p)
    return p


def has_drawing(elem) -> bool:
    return elem.find(".//" + qn("w:drawing")) is not None


def elem_text(elem) -> str:
    return "".join(elem.itertext()).strip()


def resize_drawing_width(elem, max_width_inches: float):
    """Scale down drawing extent slightly if needed so it fits cleanly inside margins."""
    max_emu = int(max_width_inches * 914400)
    for extent in elem.findall(".//" + qn("wp:extent")):
        cx = int(extent.get("cx", "0"))
        cy = int(extent.get("cy", "0"))
        if cx > max_emu and cx > 0:
            scale = max_emu / cx
            extent.set("cx", str(max_emu))
            extent.set("cy", str(int(cy * scale)))
            # Update nested a:ext as well
            for a_ext in elem.findall(".//" + qn("a:ext")):
                acx = int(a_ext.get("cx", "0"))
                if acx == cx:
                    a_ext.set("cx", str(max_emu))
                    a_ext.set("cy", str(int(cy * scale)))


def main():
    doc = docx.Document(str(SRC_DOCX))
    body = doc.element.body

    # Tighter DSJ-style academic page margins (0.60 in L/R gives ~3.53 in per column!)
    for sec in doc.sections:
        sec.top_margin = Inches(0.62)
        sec.bottom_margin = Inches(0.60)
        sec.left_margin = Inches(0.58)
        sec.right_margin = Inches(0.58)
        for hdr in (sec.first_page_header, sec.header, sec.even_page_header):
            for hp in hdr.paragraphs:
                if "Single-Column Format" in hp.text:
                    for run in hp.runs:
                        if "Single-Column" in run.text:
                            run.text = run.text.replace("Single-Column", "Two-Column")
            for t_el in hdr._element.findall(".//" + qn("w:t")):
                if t_el.text and "Single-Column" in t_el.text:
                    t_el.text = t_el.text.replace("Single-Column", "Two-Column")
            for t_el in hdr._element.findall(".//" + qn("w:t")):
                if t_el.text and "Single" in t_el.text:
                    t_el.text = t_el.text.replace("Single", "Two")

    # Grab base sectPr before modifying
    final_sect_pr = body.find(qn("w:sectPr"))
    base_sect_pr = copy.deepcopy(final_sect_pr)

    # Update Page 1 top banner label from Single-Column to Two-Column
    for p in doc.paragraphs[:5]:
        if "Single-Column Format" in p.text:
            for r in p.runs:
                if "Single-Column Format" in r.text:
                    r.text = r.text.replace("Single-Column Format", "Two-Column Format")

    # Snapshot top-level body children (excluding trailing sectPr)
    children = [el for el in list(body) if el.tag != qn("w:sectPr")]

    # Determine desired column count for each child element:
    # - Header block (up to "1. INTRODUCTION") -> 1 col
    # - Wide tables (w:tbl) and their immediately preceding caption paragraph ("Table X.") -> 1 col
    # - Wide figures (has_drawing) and their immediately following caption paragraph ("Fig. X.") -> 1 col
    # - Code/algorithm block (Consolas) -> 1 col (prevents ugly wrapping of Algorithm 1)
    # - Everything else (prose, bullets, equations, headings, References, Contributors) -> 2 col
    col_map = [2] * len(children)

    # 1. Mark header block up to "1. INTRODUCTION" as 1-col
    in_header = True
    for i, el in enumerate(children):
        txt = elem_text(el)
        if txt.startswith("1. INTRODUCTION"):
            in_header = False
        if in_header:
            col_map[i] = 1

    # 2. Mark tables (+ their preceding "Table X." caption) and figures (+ caption) as 1-col
    for i, el in enumerate(children):
        if el.tag == qn("w:tbl"):
            col_map[i] = 1
            # Keep Table caption full-width (scan back up to 8 paragraphs? No — put only table + immediate title if adjacent)
            if i > 0 and elem_text(children[i - 1]).startswith("Table "):
                col_map[i - 1] = 1
        elif has_drawing(el):
            col_map[i] = 1
            resize_drawing_width(el, 6.75)
            # Tighten outer frame border around Fig. 2 so it hugs the image evenly
            pPr_img = el.find(qn("w:pPr"))
            if pPr_img is not None and pPr_img.find(qn("w:pBdr")) is not None:
                old_ind = pPr_img.find(qn("w:ind"))
                if old_ind is not None:
                    pPr_img.remove(old_ind)
                pPr_img.append(parse_xml(f'<w:ind {nsdecls("w")} w:left="750" w:right="750"/>'))
            if i + 1 < len(children) and elem_text(children[i + 1]).startswith("Fig."):
                col_map[i + 1] = 1
        elif "Algorithm 1:" in elem_text(el):
            col_map[i] = 1

    # Adjust font sizes slightly inside 2-column paragraphs for classic crisp DSJ density
    for i, el in enumerate(children):
        if el.tag != qn("w:p"):
            continue
        txt = elem_text(el)
        if not txt:
            continue
        is_title = (i < 5 and ("Ceiling-Aware Hybrid" in txt))
        is_h1 = (txt.startswith(("1. ", "2. ", "3. ", "4. ", "5. ", "6. ", "REFERENCES", "CONTRIBUTORS")) and len(txt) < 60)
        is_h2 = (any(txt.startswith(p) for p in ("1.", "2.", "3.", "4.", "5.")) and not is_h1 and len(txt) < 95)

        if col_map[i] == 2 and not is_title:
            for r in el.findall(".//" + qn("w:r")):
                rPr = r.find(qn("w:rPr"))
                if rPr is None:
                    rPr = OxmlElement("w:rPr")
                    r.insert(0, rPr)
                sz = rPr.find(qn("w:sz"))
                if sz is None:
                    sz = OxmlElement("w:sz")
                    rPr.append(sz)
                szCs = rPr.find(qn("w:szCs"))
                if szCs is None:
                    szCs = OxmlElement("w:szCs")
                    rPr.append(szCs)
                if is_h1:
                    val = "21"  # 10.5 pt
                elif is_h2:
                    val = "19"  # 9.5 pt
                elif txt.startswith("[") and "]  " in txt[:6]:
                    val = "15"  # 7.5 pt crisp DSJ references
                else:
                    val = "17"  # 8.5 pt crisp DSJ 2-column body
                sz.set(qn("w:val"), val)
                szCs.set(qn("w:val"), val)
            # Tighten paragraph spacing in 2-col body
            pPr = el.find(qn("w:pPr"))
            if pPr is None:
                pPr = OxmlElement("w:pPr")
                el.insert(0, pPr)
            sp = pPr.find(qn("w:spacing"))
            if sp is not None:
                pPr.remove(sp)
            if is_h1:
                pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="160" w:after="55" w:line="225" w:lineRule="auto"/>'))
            elif is_h2:
                pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="115" w:after="35" w:line="215" w:lineRule="auto"/>'))
            elif txt.startswith("[") and "]  " in txt[:6]:
                pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="0" w:after="30" w:line="200" w:lineRule="auto"/>'))
            else:
                pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="0" w:after="55" w:line="215" w:lineRule="auto"/>'))
        elif col_map[i] == 1 and el.tag == qn("w:p") and "Algorithm 1:" in txt:
            # Slightly widen line readability for Algorithm 1
            for r in el.findall(".//" + qn("w:r")):
                rPr = r.find(qn("w:rPr"))
                if rPr is not None:
                    sz = rPr.find(qn("w:sz"))
                    if sz is not None:
                        sz.set(qn("w:val"), "16")  # 8 pt monospace

    # Insert continuous section breaks ONLY where column count changes!
    for i in range(len(children) - 1):
        if col_map[i] != col_map[i + 1]:
            insert_section_break_after(children[i], col_map[i], base_sect_pr, continuous=True)

    # Set final trailing sectPr to match the last element's column count (2 cols for Contributors!)
    last_cols = col_map[-1]
    new_final = make_sect_pr(last_cols, base_sect_pr, continuous=True)
    body.replace(final_sect_pr, new_final)

    doc.save(str(OUT_DOCX))
    for dst in (DESKTOP_DOCX, DOWNLOADS_DOCX):
        for suffix in ("", "_v2", "_Final"):
            cand = dst if not suffix else dst.with_name(dst.stem + suffix + dst.suffix)
            try:
                shutil.copy2(OUT_DOCX, cand)
                print(f"Copied to: {cand}")
                break
            except PermissionError:
                continue

    n_breaks = sum(1 for i in range(len(children) - 1) if col_map[i] != col_map[i + 1])
    print(f"Saved 2-column DSJ DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size} bytes, {n_breaks} section transitions)")


if __name__ == "__main__":
    main()
