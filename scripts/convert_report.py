import re
import html
from pathlib import Path

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_LINE_SPACING
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Preformatted, Table as RLTable, TableStyle

SRC = Path('REPORT_40P_EN_DRAFT.md')
DOCX_OUT = SRC.with_suffix('.docx')
PDF_OUT = SRC.with_suffix('.pdf')

text = SRC.read_text(encoding='utf-8')
lines = text.splitlines()


def is_md_table_separator_cell(cell: str) -> bool:
    normalized = cell.strip().replace(' ', '')
    return bool(re.match(r'^:?-{3,}:?$', normalized))


def parse_md_table_rows(table_lines):
    rows = []
    for raw in table_lines:
        raw = raw.strip()
        if not raw.startswith('|'):
            continue
        parts = [part.strip() for part in raw.strip('|').split('|')]
        rows.append(parts)
    if len(rows) >= 2 and all(is_md_table_separator_cell(cell) for cell in rows[1]):
        rows = [rows[0]] + rows[2:]
    return rows

# ---------------- DOCX ----------------

doc = Document()

# Academic DOCX typography and spacing
normal_style = doc.styles['Normal']
normal_style.font.name = 'Times New Roman'
normal_style.font.size = Pt(12)
normal_fmt = normal_style.paragraph_format
normal_fmt.space_before = Pt(0)
normal_fmt.space_after = Pt(0)
normal_fmt.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
normal_fmt.line_spacing = 1.5

for heading_name, size in [('Heading 1', 16), ('Heading 2', 14), ('Heading 3', 13), ('Heading 4', 12)]:
    h = doc.styles[heading_name]
    h.font.name = 'Times New Roman'
    h.font.size = Pt(size)
    f = h.paragraph_format
    f.space_before = Pt(6)
    f.space_after = Pt(3)
    f.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    f.line_spacing = 1.5

def add_code_block_docx(code_lines):
    if not code_lines:
        return
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    p.paragraph_format.line_spacing = 1.5
    run = p.add_run("\n".join(code_lines))
    run.font.name = 'Consolas'
    run.font.size = Pt(10)

in_code = False
code_buf = []
i = 0

while i < len(lines):
    line = lines[i]
    if line.strip().startswith('```'):
        if in_code:
            add_code_block_docx(code_buf)
            code_buf = []
            in_code = False
        else:
            in_code = True
        i += 1
        continue

    if in_code:
        code_buf.append(line)
        i += 1
        continue

    if line.strip().startswith('|'):
        table_lines = [line]
        i += 1
        while i < len(lines) and lines[i].strip().startswith('|'):
            table_lines.append(lines[i])
            i += 1
        rows = parse_md_table_rows(table_lines)
        if rows:
            max_cols = max(len(r) for r in rows)
            table = doc.add_table(rows=len(rows), cols=max_cols)
            table.style = 'Table Grid'
            for r_idx, row in enumerate(rows):
                for c_idx in range(max_cols):
                    cell_text = row[c_idx] if c_idx < len(row) else ''
                    table.cell(r_idx, c_idx).text = cell_text
        continue

    if not line.strip():
        # Skip explicit empty paragraphs to reduce vertical whitespace.
        i += 1
        continue

    m = re.match(r'^(#{1,6})\s+(.*)$', line)
    if m:
        level = len(m.group(1))
        title = m.group(2).strip()
        doc.add_heading(title, level=min(level, 4))
        i += 1
        continue

    m = re.match(r'^\s*[-*]\s+(.*)$', line)
    if m:
        doc.add_paragraph(m.group(1).strip(), style='List Bullet')
        i += 1
        continue

    m = re.match(r'^\s*\d+\.\s+(.*)$', line)
    if m:
        doc.add_paragraph(m.group(1).strip(), style='List Number')
        i += 1
        continue

    doc.add_paragraph(line)
    i += 1

if code_buf:
    add_code_block_docx(code_buf)

docx_saved = False
try:
    doc.save(DOCX_OUT)
    docx_saved = True
except PermissionError:
    print(f'Warning: could not write {DOCX_OUT} (file is in use). Skipping DOCX save.')

# ---------------- PDF ----------------

styles = getSampleStyleSheet()
normal = styles['BodyText']
normal.fontName = 'Times-Roman'
normal.fontSize = 12
normal.leading = 18

h1 = ParagraphStyle('H1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=16, leading=24, spaceBefore=6, spaceAfter=4)
h2 = ParagraphStyle('H2', parent=styles['Heading2'], fontName='Helvetica-Bold', fontSize=14, leading=21, spaceBefore=5, spaceAfter=3)
h3 = ParagraphStyle('H3', parent=styles['Heading3'], fontName='Helvetica-Bold', fontSize=13, leading=19.5, spaceBefore=4, spaceAfter=2)
list_style = ParagraphStyle('List', parent=normal, leftIndent=14, firstLineIndent=-8)
code_style = ParagraphStyle(
    'Code',
    parent=normal,
    fontName='Courier',
    fontSize=10,
    leading=15,
    leftIndent=6,
    rightIndent=6,
    backColor=colors.whitesmoke,
)

story = []
in_code = False
code_buf = []
i = 0


def flush_code_pdf():
    global code_buf
    if code_buf:
        story.append(Preformatted('\n'.join(code_buf), code_style))
        code_buf = []

while i < len(lines):
    line = lines[i]
    if line.strip().startswith('```'):
        if in_code:
            flush_code_pdf()
            in_code = False
        else:
            in_code = True
        i += 1
        continue

    if in_code:
        code_buf.append(line)
        i += 1
        continue

    if line.strip().startswith('|'):
        table_lines = [line]
        i += 1
        while i < len(lines) and lines[i].strip().startswith('|'):
            table_lines.append(lines[i])
            i += 1
        rows = parse_md_table_rows(table_lines)
        if rows:
            table = RLTable(rows, hAlign='LEFT')
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, 1), (-1, -1), 'Times-Roman'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('LEFTPADDING', (0, 0), (-1, -1), 4),
                ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                ('TOPPADDING', (0, 0), (-1, -1), 3),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ]))
            story.append(table)
        continue

    if not line.strip():
        i += 1
        continue

    m = re.match(r'^(#{1,6})\s+(.*)$', line)
    if m:
        lvl = len(m.group(1))
        txt = html.escape(m.group(2).strip())
        if lvl == 1:
            story.append(Paragraph(txt, h1))
        elif lvl == 2:
            story.append(Paragraph(txt, h2))
        else:
            story.append(Paragraph(txt, h3))
        i += 1
        continue

    m = re.match(r'^\s*[-*]\s+(.*)$', line)
    if m:
        txt = html.escape(m.group(1).strip())
        story.append(Paragraph(f'• {txt}', list_style))
        i += 1
        continue

    m = re.match(r'^\s*\d+\.\s+(.*)$', line)
    if m:
        txt = html.escape(m.group(1).strip())
        story.append(Paragraph(txt, list_style, bulletText='1.'))
        i += 1
        continue

    story.append(Paragraph(html.escape(line), normal))
    i += 1

flush_code_pdf()

pdf = SimpleDocTemplate(
    str(PDF_OUT),
    pagesize=A4,
    leftMargin=28,
    rightMargin=28,
    topMargin=28,
    bottomMargin=28,
)
pdf.build(story)

if docx_saved:
    print(f'Created: {DOCX_OUT}')
print(f'Created: {PDF_OUT}')
