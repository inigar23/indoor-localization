import docx
from docx.oxml.text.paragraph import CT_P
from docx.oxml.table import CT_Tbl

doc_path = r"C:\Users\Ragini V S\OneDrive\Desktop\Indoor_Localization_Results_and_Discussion_6Pages.docx"
html_path = r"C:\Users\Ragini V S\OneDrive\Desktop\Indoor_Localization_Results_and_Discussion_6Pages.html"

doc = docx.Document(doc_path)
html = [
    "<!DOCTYPE html>",
    '<html lang="en">',
    "<head>",
    '<meta charset="UTF-8">',
    "<title>3D Indoor Localization: Results & Discussion (6 Pages)</title>",
    "<style>",
    "  body { font-family: 'Times New Roman', Times, serif; margin: 30px auto; max-width: 950px; line-height: 1.45; color: #0f172a; padding: 0 20px; background: #f8fafc; }",
    "  .paper-card { background: #fff; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); border-radius: 6px; padding: 36px 44px; }",
    "  h1 { text-align: center; font-size: 19pt; color: #0f172a; margin-bottom: 6px; }",
    "  .subtitle { text-align: center; font-style: italic; color: #475569; font-size: 10.5pt; margin-bottom: 8px; }",
    "  .meta { text-align: center; font-size: 8.5pt; color: #64748b; margin-bottom: 20px; border-bottom: 1.5px solid #e2e8f0; padding-bottom: 12px; }",
    "  h2 { color: #1e3a8a; border-bottom: 1.5px solid #e2e8f0; padding-bottom: 3px; margin-top: 26px; font-size: 12.5pt; }",
    "  p { text-align: justify; margin: 8px 0; font-size: 9.5pt; }",
    "  .callout { background: #eff6ff; border-left: 3.5px solid #2563eb; padding: 10px 14px; margin: 14px 0; font-style: italic; font-size: 9pt; border-radius: 4px; }",
    "  table { width: 100%; border-collapse: collapse; margin: 12px 0 4px 0; font-size: 8pt; }",
    "  th, td { border: 1px solid #cbd5e1; padding: 5px 6px; text-align: center; }",
    "  th { background: #e2e8f0; font-weight: bold; color: #0f172a; }",
    "  tr:nth-child(even) { background: #f8fafc; }",
    "  td:first-child { text-align: left; font-weight: 500; }",
    "  .caption { text-align: center; font-weight: bold; font-size: 8pt; color: #0f172a; margin-bottom: 16px; margin-top: 12px; }",
    "  @media print { body { background: #fff; margin: 0; padding: 0; } .paper-card { border: none; box-shadow: none; padding: 0; } }",
    "</style>",
    "</head>",
    "<body>",
    '<div class="paper-card">',
]

for child in doc.element.body:
    if isinstance(child, CT_P):
        p = docx.text.paragraph.Paragraph(child, doc)
        txt = p.text.strip()
        if not txt:
            continue
        if p.runs and p.runs[0].font.size and p.runs[0].font.size.pt >= 15:
            html.append(f"<h1>{txt}</h1>")
        elif p.runs and p.runs[0].font.size and p.runs[0].font.size.pt >= 10 and p.runs[0].font.bold:
            html.append(f"<h2>{txt}</h2>")
        elif txt.startswith("TABLE "):
            html.append(f'<div class="caption">{txt}</div>')
        elif txt.startswith("[") and "]" in txt:
            html.append(f'<div class="callout">{txt}</div>')
        elif "Advanced Indoor Localization" in txt:
            html.append(f'<div class="meta">{txt.replace(chr(10), "<br>")}</div>')
        elif "Comprehensive Empirical" in txt:
            html.append(f'<div class="subtitle">{txt}</div>')
        else:
            html.append(f"<p>{txt}</p>")

    elif isinstance(child, CT_Tbl):
        tbl = docx.table.Table(child, doc)
        tbl_html = ["<table>"]
        for row_idx, row in enumerate(tbl.rows):
            tbl_html.append("<tr>")
            for cell in row.cells:
                tag = "th" if row_idx == 0 else "td"
                tbl_html.append(f"<{tag}>{cell.text.strip()}</{tag}>")
            tbl_html.append("</tr>")
        tbl_html.append("</table>")
        html.append("".join(tbl_html))

html.append("</div></body></html>")
with open(html_path, "w", encoding="utf-8") as f:
    f.write("\n".join(html))
print("Saved 6-page HTML version successfully to Desktop!")
