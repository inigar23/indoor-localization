"""
Publication-Grade Native Word Math (OMML) & Rich Inline Subscript/Superscript Formatter.

1. Builds true editable Microsoft Word OMML (<m:oMathPara><m:oMath>) display equations
   with real square-root radicals, stacked summation limits, hat/bar accents, superscripts,
   subscripts, and right-aligned equation numbers (1)-(5).
2. Parses inline math tokens inside ordinary Word paragraphs, bullets, captions, and tables,
   converting raw tokens like p_hat, a_i, G^{-1}, H^T, u_{i,z}, σ_i^2, m^2, etc. into proper
   Times New Roman / Cambria Math italic runs with genuine Word subscript/superscript styling,
   while preserving code/filenames (complex_out.csv, long_out.csv, run_novelty_experiments.py).
"""

import re
from typing import List, Tuple

from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

M_NS = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _mr(text: str, italic: bool = True, bold: bool = False) -> str:
    """OMML math run (<m:r>)."""
    safe = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    sty = ""
    if bold and italic:
        sty = '<m:rPr><m:sty m:val="bi"/></m:rPr>'
    elif bold:
        sty = '<m:rPr><m:sty m:val="b"/></m:rPr>'
    elif not italic:
        sty = '<m:rPr><m:sty m:val="p"/></m:rPr>'
    return (
        f'<m:r>{sty}'
        f'<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="19"/><w:szCs w:val="19"/></w:rPr>'
        f'<m:t xml:space="preserve">{safe}</m:t></m:r>'
    )


def _sub(base_xml: str, sub_xml: str) -> str:
    return f'<m:sSub><m:e>{base_xml}</m:e><m:sub>{sub_xml}</m:sub></m:sSub>'


def _sup(base_xml: str, sup_xml: str) -> str:
    return f'<m:sSup><m:e>{base_xml}</m:e><m:sup>{sup_xml}</m:sup></m:sSup>'


def _subsup(base_xml: str, sub_xml: str, sup_xml: str) -> str:
    return f'<m:sSubSup><m:e>{base_xml}</m:e><m:sub>{sub_xml}</m:sub><m:sup>{sup_xml}</m:sup></m:sSubSup>'


def _hat(base_xml: str) -> str:
    return f'<m:acc><m:accPr><m:chr m:val="&#x0302;"/></m:accPr><m:e>{base_xml}</m:e></m:acc>'


def _bar(base_xml: str) -> str:
    return f'<m:bar><m:barPr><m:pos m:val="top"/></m:barPr><m:e>{base_xml}</m:e></m:bar>'


def _rad(inner_xml: str) -> str:
    return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{inner_xml}</m:e></m:rad>'


def _nary_sum(sub_xml: str, sup_xml: str, body_xml: str) -> str:
    return (
        f'<m:nary><m:naryPr><m:chr m:val="&#x2211;"/><m:limLoc m:val="undOvr"/></m:naryPr>'
        f'<m:sub>{sub_xml}</m:sub><m:sup>{sup_xml}</m:sup><m:e>{body_xml}</m:e></m:nary>'
    )


def _lim_low(base_xml: str, lim_xml: str) -> str:
    return f'<m:limLow><m:e>{base_xml}</m:e><m:lim>{lim_xml}</m:lim></m:limLow>'


def _frac(num_xml: str, den_xml: str) -> str:
    return f'<m:f><m:num>{num_xml}</m:num><m:den>{den_xml}</m:den></m:f>'


def _delim(inner_xml: str, beg: str = "(", end: str = ")") -> str:
    return f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/></m:dPr><m:e>{inner_xml}</m:e></m:d>'


def get_omml_equations() -> dict:
    """Returns dict of equation_id -> (omml_inner_xml, eq_number_str)."""
    # Eq (1): Bounded Two-Stage NLLS Estimator
    eq1_domain = (
        _mr("p", bold=True, italic=False)
        + _mr("∈", italic=False)
        + _mr("[0,", italic=False) + _sub(_mr("L"), _mr("x")) + _mr("]×[0,", italic=False)
        + _sub(_mr("L"), _mr("y")) + _mr("]×[0,", italic=False)
        + _sub(_mr("L"), _mr("z")) + _mr("]", italic=False)
    )
    eq1_term = _sup(
        _delim(
            _sub(_delim(_mr("p", bold=True, italic=False) + _mr(" − ", italic=False) + _sub(_mr("a", bold=True, italic=False), _mr("i")), "‖", "‖"), _mr("2", italic=False))
            + _mr(" − ", italic=False)
            + _sub(_mr("d"), _mr("i")),
            "(", ")"
        ),
        _mr("2", italic=False)
    )
    eq1 = (
        _hat(_mr("p", bold=True, italic=False))
        + _mr(" = ", italic=False)
        + _lim_low(_mr("arg min", italic=False), eq1_domain)
        + _mr(" ", italic=False)
        + _nary_sum(_mr("i=1", italic=False), _mr("M"), eq1_term)
    )

    # Eq (2): Range model & Linearized Fisher / CRLB
    eq2 = (
        _mr("G", bold=True, italic=False)
        + _mr(" = ", italic=False)
        + _sup(_mr("H", bold=True, italic=False), _mr("T"))
        + _mr("H", bold=True, italic=False)
        + _mr(",    ", italic=False)
        + _mr("Q", bold=True, italic=False)
        + _mr(" = ", italic=False)
        + _sup(_mr("G", bold=True, italic=False), _mr("−1", italic=False))
        + _mr(",    Cov", italic=False)
        + _delim(_hat(_mr("p", bold=True, italic=False)), "(", ")")
        + _mr(" ≥ ", italic=False)
        + _sup(_mr("σ"), _mr("2", italic=False))
        + _mr("Q", bold=True, italic=False)
    )

    # Eq (3): GDOP, HDOP, VDOP with real square roots
    eq3 = (
        _mr("GDOP = ", italic=False)
        + _rad(_sub(_mr("Q"), _mr("11", italic=False)) + _mr(" + ", italic=False) + _sub(_mr("Q"), _mr("22", italic=False)) + _mr(" + ", italic=False) + _sub(_mr("Q"), _mr("33", italic=False)))
        + _mr(",   HDOP = ", italic=False)
        + _rad(_sub(_mr("Q"), _mr("11", italic=False)) + _mr(" + ", italic=False) + _sub(_mr("Q"), _mr("22", italic=False)))
        + _mr(",   VDOP = ", italic=False)
        + _rad(_sub(_mr("Q"), _mr("33", italic=False)))
    )

    # Eq (4): Unified 5-term COF-GDOP Multi-Objective Fitness
    eq4 = (
        _sub(_mr("J"), _mr("COF", italic=False))
        + _delim(_mr("A", bold=True, italic=False), "(", ")")
        + _mr(" = ", italic=False)
        + _sub(_bar(_mr("GDOP", italic=False)), _mr("LOS", italic=False))
        + _mr(" + ", italic=False)
        + _sub(_mr("λ"), _mr("v")) + _sub(_bar(_mr("VDOP", italic=False)), _mr("LOS", italic=False))
        + _mr(" + ", italic=False)
        + _sub(_mr("λ"), _mr("95", italic=False)) + _sub(_mr("P", italic=False), _mr("95", italic=False)) + _delim(_sub(_mr("GDOP", italic=False), _mr("LOS", italic=False)), "(", ")")
        + _mr(" + ", italic=False)
        + _sub(_mr("λ"), _mr("NLOS", italic=False)) + _sub(_bar(_mr("f")), _mr("NLOS", italic=False))
        + _mr(" + ", italic=False)
        + _sub(_mr("λ"), _mr("m")) + _sub(_mr("Φ", italic=False), _mr("mount", italic=False)) + _delim(_mr("A", bold=True, italic=False), "(", ")")
        + _mr(" + ", italic=False)
        + _sub(_mr("Φ", italic=False), _mr("sep", italic=False)) + _delim(_mr("A", bold=True, italic=False), "(", ")")
        + _mr(" + ", italic=False)
        + _sub(_mr("Φ", italic=False), _mr("obs", italic=False)) + _delim(_mr("A", bold=True, italic=False), "(", ")")
    )

    # Eq (5): Stage-2 Closed-Form RBF-Ridge Residual Bias Corrector
    eq5 = (
        _mr("W", bold=True, italic=False)
        + _mr(" = ", italic=False)
        + _sup(
            _delim(_sup(_mr("Φ", italic=False, bold=True), _mr("T")) + _mr("Φ", italic=False, bold=True) + _mr(" + ", italic=False) + _mr("α") + _mr("I", bold=True, italic=False), "(", ")"),
            _mr("−1", italic=False)
        )
        + _sup(_mr("Φ", italic=False, bold=True), _mr("T")) + _mr("E", bold=True, italic=False)
        + _mr(",     ", italic=False)
        + _sub(_mr("p", bold=True, italic=False), _mr("corr", italic=False))
        + _mr(" = clip", italic=False)
        + _delim(_hat(_mr("p", bold=True, italic=False)) + _mr(" − ", italic=False) + _mr("Φ", italic=False, bold=True) + _mr("W", bold=True, italic=False) + _mr(", Ω", italic=False), "(", ")")
    )

    # Eq (6): Unit LOS vector for Ceiling Trap proof
    eq6 = (
        _sub(_mr("u", bold=True, italic=False), _mr("i"))
        + _mr(" = ", italic=False)
        + _frac(
            _mr("p", bold=True, italic=False) + _mr(" − ", italic=False) + _sub(_mr("a", bold=True, italic=False), _mr("i")),
            _sub(_delim(_mr("p", bold=True, italic=False) + _mr(" − ", italic=False) + _sub(_mr("a", bold=True, italic=False), _mr("i")), "‖", "‖"), _mr("2", italic=False))
        )
        + _mr("  ⇒  ", italic=False)
        + _sub(_mr("u"), _mr("i,z"))
        + _mr(" = ", italic=False)
        + _frac(
            _mr("z") + _mr(" − ", italic=False) + _sub(_mr("z"), _mr("c")),
            _sub(_delim(_mr("p", bold=True, italic=False) + _mr(" − ", italic=False) + _sub(_mr("a", bold=True, italic=False), _mr("i")), "‖", "‖"), _mr("2", italic=False))
        )
    )

    # Eq (7): Range measurement model
    eq7 = (
        _sub(_mr("d"), _mr("i"))
        + _mr(" = max", italic=False)
        + _delim(
            _mr("0.01, ", italic=False)
            + _sub(_delim(_mr("p", bold=True, italic=False) + _mr(" − ", italic=False) + _sub(_mr("a", bold=True, italic=False), _mr("i")), "‖", "‖"), _mr("2", italic=False))
            + _mr(" + ", italic=False) + _sub(_mr("b"), _mr("i"))
            + _mr(" + ", italic=False) + _sub(_mr("ε"), _mr("i")),
            "(", ")"
        )
        + _mr(",   ", italic=False)
        + _sub(_mr("ε"), _mr("i"))
        + _mr(" ∼ ", italic=False)
        + _mr("N", italic=True)
        + _delim(_mr("0, ", italic=False) + _subsup(_mr("σ"), _mr("i"), _mr("2", italic=False)), "(", ")")
    )

    return {
        "range_model": (eq7, "(1)"),
        "nlls": (eq1, "(2)"),
        "fisher": (eq2, "(3)"),
        "dop": (eq3, "(4)"),
        "unit_vec": (eq6, "(5)"),
        "cof_gdop": (eq4, "(6)"),
        "ridge": (eq5, "(7)"),
    }


def add_omml_equation_block(doc, eq_key: str, width_in: float = 6.95):
    """Inserts a borderless 2-cell table: centered native Word OMML equation + right-aligned (N)."""
    eqs = get_omml_equations()
    inner_xml, num_str = eqs[eq_key]

    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # Borderless clean styling
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="none"/><w:bottom w:val="none"/>'
        f'  <w:left w:val="none"/><w:right w:val="none"/>'
        f'  <w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tbl._tbl.tblPr.append(borders)

    c_eq, c_num = tbl.rows[0].cells
    c_eq.width = Inches(width_in - 0.55)
    c_num.width = Inches(0.55)

    # Set exact cell widths in XML
    for cell, w_twips in ((c_eq, int((width_in - 0.55) * 1440)), (c_num, int(0.55 * 1440))):
        tcPr = cell._tc.get_or_add_tcPr()
        tcW = parse_xml(f'<w:tcW {nsdecls("w")} w:w="{w_twips}" w:type="dxa"/>')
        tcPr.append(tcW)
        tcMar = parse_xml(
            f'<w:tcMar {nsdecls("w")}>'
            f'<w:top w:w="55" w:type="dxa"/><w:bottom w:w="55" w:type="dxa"/>'
            f'<w:left w:w="20" w:type="dxa"/><w:right w:w="20" w:type="dxa"/>'
            f'</w:tcMar>'
        )
        tcPr.append(tcMar)
        tcPr.append(parse_xml(f'<w:vAlign {nsdecls("w")} w:val="center"/>'))

    p_eq = c_eq.paragraphs[0]
    p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq.paragraph_format.space_before = Pt(2)
    p_eq.paragraph_format.space_after = Pt(2)
    omath_para = parse_xml(f'<m:oMathPara {M_NS}><m:oMath>{inner_xml}</m:oMath></m:oMathPara>')
    p_eq._p.append(omath_para)

    p_num = c_num.paragraphs[0]
    p_num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_num.paragraph_format.space_before = Pt(2)
    p_num.paragraph_format.space_after = Pt(2)
    rn = p_num.add_run(num_str)
    rn.font.name = "Times New Roman"
    rn.font.size = Pt(9.2)
    rn.font.color.rgb = RGBColor(0, 0, 0)


# =============================================================================
# Inline Math Formatter: Converts EVERY raw _, ^, {} math token into real
# Word subscript/superscript/italic runs with zero ugly ASCII leftovers.
# =============================================================================

# Exact token dictionary -> list of (text, style) where style in {"n","i","b","sub","sup","subi","supi","bi"}
# Ordered longest-first so compound tokens match before shorter prefixes!
INLINE_MATH_MAP: List[Tuple[str, List[Tuple[str, str]]]] = [
    ("d_i = max(0.01, ||p − a_i||_2 + b_i + ε_i)", [
        ("d", "i"), ("i", "subi"), (" = max(0.01, ‖", "n"), ("p", "b"), (" − ", "n"),
        ("a", "b"), ("i", "subi"), ("‖", "n"), ("2", "sub"), (" + ", "n"),
        ("b", "i"), ("i", "subi"), (" + ", "n"), ("ε", "i"), ("i", "subi"), (")", "n"),
    ]),
    ("u_i = (p − a_i) / ||p − a_i||_2", [
        ("u", "b"), ("i", "subi"), (" = (", "n"), ("p", "b"), (" − ", "n"),
        ("a", "b"), ("i", "subi"), (") / ‖", "n"), ("p", "b"), (" − ", "n"),
        ("a", "b"), ("i", "subi"), ("‖", "n"), ("2", "sub"),
    ]),
    ("u_{i,z} = (z − z_c) / ||p − a_i||_2", [
        ("u", "i"), ("i,z", "subi"), (" = (", "n"), ("z", "i"), (" − ", "n"),
        ("z", "i"), ("c", "subi"), (") / ‖", "n"), ("p", "b"), (" − ", "n"),
        ("a", "b"), ("i", "subi"), ("‖", "n"), ("2", "sub"),
    ]),
    ("exp(−γ||X_s − C||^2)", [
        ("exp(−", "n"), ("γ", "i"), ("‖", "n"), ("X", "b"), ("s", "subi"),
        (" − ", "n"), ("C", "b"), ("‖", "n"), ("2", "sup"), (")", "n"),
    ]),
    ("W = (Φ^T Φ + α I)^{-1} Φ^T E", [
        ("W", "b"), (" = (", "n"), ("Φ", "b"), ("T", "supi"), ("Φ", "b"),
        (" + ", "n"), ("α", "i"), ("I", "b"), (")", "n"), ("−1", "sup"),
        ("Φ", "b"), ("T", "supi"), ("E", "b"),
    ]),
    ("p_corr = clip(p_hat − e_hat, room bounds)", [
        ("p", "b"), ("corr", "sub"), (" = clip(", "n"), ("p\u0302", "b"), (" − ", "n"),
        ("e\u0302", "b"), (", Ω)", "n"),
    ]),
    ("Φ = [1, X_s, exp(−γ||X_s − C||^2)]", [
        ("Φ", "b"), (" = [1, ", "n"), ("X", "b"), ("s", "subi"), (", exp(−", "n"),
        ("γ", "i"), ("‖", "n"), ("X", "b"), ("s", "subi"), (" − ", "n"),
        ("C", "b"), ("‖", "n"), ("2", "sup"), (")]", "n"),
    ]),
    ("ε_i ~ N(0, σ_i^2)", [
        ("ε", "i"), ("i", "subi"), (" ∼ ", "n"), ("N", "i"), ("(0, ", "n"),
        ("σ", "i"), ("i", "subi"), ("2", "sup"), (")", "n"),
    ]),
    ("Cov(p_hat) ≥ σ^2 Q", [
        ("Cov(", "n"), ("p\u0302", "b"), (") ≥ ", "n"), ("σ", "i"), ("2", "sup"), (" ", "n"), ("Q", "b"),
    ]),
    ("a_i = [x_i, y_i, z_i]^T ∈ R^3", [
        ("a", "b"), ("i", "subi"), (" = [", "n"), ("x", "i"), ("i", "subi"), (", ", "n"),
        ("y", "i"), ("i", "subi"), (", ", "n"), ("z", "i"), ("i", "subi"), ("]", "n"),
        ("T", "supi"), (" ∈ ℝ", "n"), ("3", "sup"),
    ]),
    ("p = [x, y, z]^T", [("p", "b"), (" = [", "n"), ("x, y, z", "i"), ("]", "n"), ("T", "supi")]),
    ("[0, Lx] × [0, Ly] × [0, Lz]", [
        ("[0, ", "n"), ("L", "i"), ("x", "subi"), ("] × [0, ", "n"),
        ("L", "i"), ("y", "subi"), ("] × [0, ", "n"), ("L", "i"), ("z", "subi"), ("]", "n"),
    ]),
    ("G_33 = Σ u_{i,z}^2 → 0", [
        ("G", "i"), ("33", "sub"), (" = ∑ ", "n"), ("u", "i"), ("i,z", "subi"),
        ("2", "sup"), (" → 0", "n"),
    ]),
    ("p_0 = A^+ b", [("p", "b"), ("0", "sub"), (" = ", "n"), ("A", "b"), ("+", "sup"), ("b", "b")]),
    ("A p_0 = b", [("A", "b"), ("p", "b"), ("0", "sub"), (" = ", "n"), ("b", "b")]),
    ("H ∈ R^{M×3}", [("H", "b"), (" ∈ ℝ", "n"), ("M×3", "supi")]),
    ("G = H^T H", [("G", "b"), (" = ", "n"), ("H", "b"), ("T", "supi"), ("H", "b")]),
    ("Q = G^{-1}", [("Q", "b"), (" = ", "n"), ("G", "b"), ("−1", "sup")]),
    ("z_i = z_c", [("z", "i"), ("i", "subi"), (" = ", "n"), ("z", "i"), ("c", "subi")]),
    ("z → z_c", [("z", "i"), (" → ", "n"), ("z", "i"), ("c", "subi")]),
    ("u_{i,z} → 0", [("u", "i"), ("i,z", "subi"), (" → 0", "n")]),
    ("{q_k}_{k=1}^{K}", [
        ("{", "n"), ("q", "b"), ("k", "subi"), ("}", "n"),
        ("k=1", "sub"), ("K", "supi"),
    ]),
    ("u_{i,z}", [("u", "i"), ("i,z", "subi")]),
    ("x_min", [("x", "i"), ("min", "sub")]),
    ("x_max", [("x", "i"), ("max", "sub")]),
    ("y_min", [("y", "i"), ("min", "sub")]),
    ("y_max", [("y", "i"), ("max", "sub")]),
    ("z_min", [("z", "i"), ("min", "sub")]),
    ("z_max", [("z", "i"), ("max", "sub")]),
    ("t_min", [("t", "i"), ("min", "sub")]),
    ("t_max", [("t", "i"), ("max", "sub")]),
    ("z_low", [("z", "i"), ("low", "sub")]),
    ("z_high", [("z", "i"), ("high", "sub")]),
    ("x_hat", [("x\u0302", "i")]),
    ("y_hat", [("y\u0302", "i")]),
    ("z_hat", [("z\u0302", "i")]),
    ("p_hat", [("p\u0302", "b")]),
    ("e_hat", [("e\u0302", "b")]),
    ("p_corr", [("p", "b"), ("corr", "sub")]),
    ("p_0", [("p", "b"), ("0", "sub")]),
    ("σ_nlos", [("σ", "i"), ("NLOS", "sub")]),
    ("σ_i^2", [("σ", "i"), ("i", "subi"), ("2", "sup")]),
    ("σ^2", [("σ", "i"), ("2", "sup")]),
    ("m^2", [("m", "n"), ("2", "sup")]),
    ("m^3", [("m", "n"), ("3", "sup")]),
    ("λ_nlos", [("λ", "i"), ("NLOS", "sub")]),
    ("λ_95", [("λ", "i"), ("95", "sub")]),
    ("λ_v", [("λ", "i"), ("v", "subi")]),
    ("λ_m", [("λ", "i"), ("m", "subi")]),
    ("Φ_mount(A)", [("Φ", "i"), ("mount", "sub"), ("(", "n"), ("A", "b"), (")", "n")]),
    ("Φ_sep(A)", [("Φ", "i"), ("sep", "sub"), ("(", "n"), ("A", "b"), (")", "n")]),
    ("Φ_obs(A)", [("Φ", "i"), ("obs", "sub"), ("(", "n"), ("A", "b"), (")", "n")]),
    ("Φ_mount", [("Φ", "i"), ("mount", "sub")]),
    ("Φ_sep", [("Φ", "i"), ("sep", "sub")]),
    ("Φ_obs", [("Φ", "i"), ("obs", "sub")]),
    ("P_DE(t)", [("P", "i"), ("DE", "sub"), ("(", "n"), ("t", "i"), (")", "n")]),
    ("P_DE", [("P", "i"), ("DE", "sub")]),
    ("M_LOS", [("M", "i"), ("LOS", "sub")]),
    ("J_COF", [("J", "i"), ("COF", "sub")]),
    ("VDOP_est", [("VDOP", "n"), ("est", "sub")]),
    ("GDOP_LOS", [("GDOP", "n"), ("LOS", "sub")]),
    ("VDOP_LOS", [("VDOP", "n"), ("LOS", "sub")]),
    ("p_holm", [("p", "i"), ("holm", "sub")]),
    ("p_raw", [("p", "i"), ("raw", "sub")]),
    ("f_scale", [("f", "i"), ("scale", "sub")]),
    ("v_max", [("v", "i"), ("max", "sub")]),
    ("c_1", [("c", "i"), ("1", "sub")]),
    ("c_2", [("c", "i"), ("2", "sub")]),
    ("f_NLOS", [("f", "i"), ("NLOS", "sub")]),
    ("n_NLOS", [("n", "i"), ("NLOS", "sub")]),
    ("x_f", [("x", "b"), ("f", "subi")]),
    ("X_s", [("X", "b"), ("s", "subi")]),
    ("O_k", [("O", "i"), ("k", "subi")]),
    ("Q_11", [("Q", "i"), ("11", "sub")]),
    ("Q_22", [("Q", "i"), ("22", "sub")]),
    ("Q_33", [("Q", "i"), ("33", "sub")]),
    ("G_33", [("G", "i"), ("33", "sub")]),
    ("d_mean", [("d", "i"), ("mean", "sub")]),
    ("d_std", [("d", "i"), ("std", "sub")]),
    ("d_min", [("d", "i"), ("min", "sub")]),
    ("d_max", [("d", "i"), ("max", "sub")]),
    ("r_rms", [("r", "i"), ("rms", "sub")]),
    ("r_max", [("r", "i"), ("max", "sub")]),
    ("r_mean", [("r", "i"), ("mean", "sub")]),
    ("a_i", [("a", "b"), ("i", "subi")]),
    ("b_i", [("b", "i"), ("i", "subi")]),
    ("d_i", [("d", "i"), ("i", "subi")]),
    ("ε_i", [("ε", "i"), ("i", "subi")]),
    ("u_i", [("u", "b"), ("i", "subi")]),
    ("Lx × Ly × Lz", [("L", "i"), ("x", "subi"), (" × ", "n"), ("L", "i"), ("y", "subi"), (" × ", "n"), ("L", "i"), ("z", "subi")]),
    ("R^3", [("ℝ", "n"), ("3", "sup")]),
    ("z_c", [("z", "i"), ("c", "subi")]),
    ("H^T", [("H", "b"), ("T", "supi")]),
    ("Φ^T", [("Φ", "b"), ("T", "supi")]),
    ("G^{-1}", [("G", "b"), ("−1", "sup")]),
    ("A^+", [("A", "b"), ("+", "sup")]),
    ("p_de", [("P", "i"), ("DE", "sub")]),
    ("delta_z", [("Δ", "n"), ("z", "i")]),
]

# Precompile a single regex matching any key cleanly (respecting identifier boundaries!)
_KEYS_SORTED = sorted([k for k, _ in INLINE_MATH_MAP], key=len, reverse=True)
_LOOKUP = dict(INLINE_MATH_MAP)
_TOKEN_RE = re.compile(
    "|".join(re.escape(k) for k in _KEYS_SORTED)
)


def append_rich_text(paragraph, text: str, font_name: str = "Times New Roman", font_size: float = 9.8,
                     base_bold: bool = False, base_italic: bool = False, color: RGBColor = RGBColor(0, 0, 0)):
    """
    Appends text to a Word paragraph, automatically formatting all math tokens
    with genuine Word subscripts, superscripts, bold vectors, and italic variables.
    Preserves filenames like complex_out.csv / long_out.csv / pop_size untouched.
    """
    # Protect exact filenames/code identifiers from partial matches (e.g. 'd_m' inside 'std_m')
    protected_words = [
        "complex_out.csv", "long_out.csv", "auvsl_uwb_complex.csv", "auvsl_uwb_long.csv",
        "run_novelty_experiments.py", "run_revised_experiments.py", "run_targeted_checks.py",
        "pop_size", "max_iter", "pbest_scores", "pbest_score",
        "mount_penalty", "nlos_blocked",
    ]
    placeholders = {}
    work = text
    for idx, pw in enumerate(protected_words):
        if pw in work:
            ph = f"\x00PROT{idx}\x00"
            placeholders[ph] = pw
            work = work.replace(pw, ph)

    def _emit(chunk: str, style: str = "n"):
        if not chunk:
            return
        r = paragraph.add_run(chunk)
        r.font.name = "Cambria Math" if any(ch in chunk for ch in "ℝ‖∑∈∼≥≤√⇒\u0302\u0304") else font_name
        r.font.size = Pt(font_size)
        r.font.color.rgb = color
        if style == "n":
            r.font.bold = base_bold
            r.font.italic = base_italic
        elif style == "i":
            r.font.bold = base_bold
            r.font.italic = True
        elif style == "b":
            r.font.bold = True
            r.font.italic = False
        elif style == "bi":
            r.font.bold = True
            r.font.italic = True
        elif style == "sub":
            r.font.bold = base_bold
            r.font.italic = False
            r.font.subscript = True
        elif style == "subi":
            r.font.bold = base_bold
            r.font.italic = True
            r.font.subscript = True
        elif style == "sup":
            r.font.bold = base_bold
            r.font.italic = False
            r.font.superscript = True
        elif style == "supi":
            r.font.bold = base_bold
            r.font.italic = True
            r.font.superscript = True

    pos = 0
    for m in _TOKEN_RE.finditer(work):
        # Skip if immediately preceded or followed by an ASCII letter/underscore (avoid breaking words like 'room_a')
        s, e = m.span()
        prev_ch = work[s - 1] if s > 0 else " "
        next_ch = work[e] if e < len(work) else " "
        if (prev_ch.isalnum() or prev_ch == "_") and m.group(0)[0].isalnum():
            # Allow things like "2m^2" or "(p_hat"
            if not (m.group(0) in ("m^2", "m^3") and prev_ch.isdigit()):
                continue
        if (next_ch.isalnum() or next_ch == "_") and m.group(0)[-1].isalnum():
            continue

        if s > pos:
            seg = work[pos:s]
            for ph, orig in placeholders.items():
                seg = seg.replace(ph, orig)
            _emit(seg, "n")
        for tok_txt, tok_style in _LOOKUP[m.group(0)]:
            _emit(tok_txt, tok_style)
        pos = e

    if pos < len(work):
        seg = work[pos:]
        for ph, orig in placeholders.items():
            seg = seg.replace(ph, orig)
        _emit(seg, "n")
