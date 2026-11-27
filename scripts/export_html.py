import os
import glob
import base64
import docx
from docx.oxml.text.paragraph import CT_P
from docx.oxml.table import CT_Tbl

PROJECT_ROOT = r"C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization"
DOCX_PATH = os.path.join(PROJECT_ROOT, "Indoor_Localization_Results_and_Discussion.docx")
DESKTOP_DIR = r"C:\Users\Ragini V S\OneDrive\Desktop"
HTML_PATH = os.path.join(DESKTOP_DIR, "Indoor_Localization_Results_and_Discussion.html")
LOCAL_HTML_PATH = os.path.join(PROJECT_ROOT, "Indoor_Localization_Results_and_Discussion.html")

doc = docx.Document(DOCX_PATH)

html = ['''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>3D Indoor Localization: Results & Discussion</title>
<style>
  body {
    font-family: 'Times New Roman', Times, serif;
    margin: 40px auto;
    max-width: 1050px;
    line-height: 1.55;
    color: #0f172a;
    padding: 0 24px;
    background: #f8fafc;
  }
  .paper-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    box-shadow: 0 10px 15px -3px rgba(0,0,0,0.07);
    border-radius: 8px;
    padding: 48px;
  }
  h1 { text-align: center; font-size: 23pt; color: #0f172a; margin-bottom: 8px; line-height: 1.25; }
  .subtitle { text-align: center; font-style: italic; color: #475569; font-size: 11.5pt; margin-bottom: 12px; }
  .meta { text-align: center; font-size: 9.5pt; color: #64748b; margin-bottom: 28px; border-bottom: 2px solid #e2e8f0; padding-bottom: 18px; }
  h2 { color: #1e3a8a; border-bottom: 2px solid #e2e8f0; padding-bottom: 4px; margin-top: 36px; font-size: 14pt; }
  h3 { color: #0f172a; margin-top: 24px; font-size: 11.5pt; }
  p { text-align: justify; margin: 10px 0; font-size: 10.5pt; }
  .callout {
    background: #eff6ff;
    border-left: 4px solid #2563eb;
    padding: 14px 18px;
    margin: 18px 0;
    font-style: italic;
    font-size: 9.5pt;
    border-radius: 4px;
  }
  .callout strong { font-style: normal; color: #1d4ed8; }
  table { width: 100%; border-collapse: collapse; margin: 16px 0 6px 0; font-size: 8.5pt; }
  th, td { border: 1px solid #cbd5e1; padding: 6px 8px; text-align: center; }
  th { background: #e2e8f0; font-weight: bold; color: #0f172a; }
  tr:nth-child(even) { background: #f8fafc; }
  td:first-child { text-align: left; font-weight: 500; }
  .caption { text-align: center; font-weight: bold; font-size: 9pt; color: #0f172a; margin-bottom: 24px; }
  .fig-container { text-align: center; margin: 26px 0 10px 0; }
  .fig-container img { max-width: 95%; height: auto; border: 1px solid #cbd5e1; border-radius: 6px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.06); }
  .fig-caption { font-size: 8.5pt; font-weight: bold; color: #475569; margin-top: 6px; margin-bottom: 24px; text-align: center; }
  @media print {
    body { background: #fff; margin: 0; padding: 0; }
    .paper-card { border: none; box-shadow: none; padding: 0; }
  }
</style>
</head>
<body>
<div class="paper-card">
''']

fig_counter = 1
body_elements = doc.element.body

for child in body_elements:
    if isinstance(child, CT_P):
        p = docx.text.paragraph.Paragraph(child, doc)
        txt = p.text.strip()
        
        # Check if contains an image drawing
        has_drawing = False
        for r in p.runs:
            if "drawing" in r._r.xml:
                has_drawing = True
                break
                
        if has_drawing:
            # find matching figure
            pattern = os.path.join(PROJECT_ROOT, "Research_Figures", f"fig{fig_counter}_*.png")
            matches = glob.glob(pattern)
            if matches:
                with open(matches[0], "rb") as f_img:
                    b64_data = base64.b64encode(f_img.read()).decode("utf-8")
                html.append(f'<div class="fig-container"><img src="data:image/png;base64,{b64_data}" alt="Figure {fig_counter}" /></div>')
                fig_counter += 1
            continue

        if not txt:
            continue

        if p.runs and p.runs[0].font.size and p.runs[0].font.size.pt >= 18:
            html.append(f'<h1>{txt}</h1>')
        elif p.runs and p.runs[0].font.size and p.runs[0].font.size.pt >= 13:
            html.append(f'<h2>{txt}</h2>')
        elif p.runs and p.runs[0].font.size and p.runs[0].font.size.pt >= 11 and p.runs[0].font.bold:
            html.append(f'<h3>{txt}</h3>')
        elif txt.startswith("TABLE "):
            html.append(f'<div class="caption">{txt}</div>')
        elif txt.startswith("Figure "):
            html.append(f'<div class="fig-caption">{txt}</div>')
        elif txt.startswith("[") and "]" in txt:
            html.append(f'<div class="callout">{txt}</div>')
        elif "Advanced Indoor Localization" in txt:
            html.append(f'<div class="meta">{txt.replace(chr(10), "<br>")}</div>')
        elif "Dedicated Multi-Table" in txt:
            html.append(f'<div class="subtitle">{txt}</div>')
        else:
            html.append(f'<p>{txt}</p>')

    elif isinstance(child, CT_Tbl):
        tbl = docx.table.Table(child, doc)
        tbl_html = ['<table>']
        for row_idx, row in enumerate(tbl.rows):
            tbl_html.append('<tr>')
            for cell in row.cells:
                tag = 'th' if row_idx == 0 else 'td'
                tbl_html.append(f'<{tag}>{cell.text.strip()}</{tag}>')
            tbl_html.append('</tr>')
        tbl_html.append('</table>')
        html.append(''.join(tbl_html))

html.append('''</div>
</body>
</html>''')

full_text = "\n".join(html)

for path in [HTML_PATH, LOCAL_HTML_PATH]:
    with open(path, "w", encoding="utf-8") as f:
        f.write(full_text)
    print(f"Saved HTML to: {path}")

print("HTML generation completed successfully!")
