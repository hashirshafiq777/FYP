"""The rendered agreement -> a Word file or a PDF (design section 8).

Both are built from the same `RenderedAgreement` the preview shows, so the file
says exactly what the screen said (R6.2). No new dependency: python-docx and
PyMuPDF are already used by the document-upload module.
"""

from __future__ import annotations

import html
import io
import re

from app.agreements.renderer import RenderedAgreement

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MIME = "application/pdf"
EXPORT_FORMATS = {"docx": DOCX_MIME, "pdf": PDF_MIME}


def safe_filename(title: str, extension: str) -> str:
    """ASCII letters, digits and hyphens only (R6.3)."""
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()[:80]
    return f"{slug or 'agreement'}.{extension}"


# ----------------------------------------------------------------------- docx


def to_docx(agreement: RenderedAgreement) -> bytes:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    document = docx.Document()
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run(agreement.title)
    run.bold = True
    run.font.size = Pt(16)

    preamble = document.add_paragraph(agreement.preamble)
    preamble.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for clause in agreement.clauses:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        paragraph.add_run(f"{clause.number}. {clause.heading}. ").bold = True
        paragraph.add_run(clause.text)

    closing = document.add_paragraph(agreement.closing)
    closing.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # Two signature blocks per row.
    signatures = agreement.signatures
    table = document.add_table(rows=(len(signatures) + 1) // 2, cols=2)
    for index, signature in enumerate(signatures):
        cell = table.cell(index // 2, index % 2)
        cell.text = ""
        cell.paragraphs[0].add_run("\n\n______________________________\n")
        cell.paragraphs[0].add_run(signature.role).bold = True
        if signature.name:
            cell.paragraphs[0].add_run(f"\n{signature.name}")
        else:
            cell.paragraphs[0].add_run("\nName: ______________________\nCNIC: ______________________")

    notice = document.add_paragraph()
    notice_run = notice.add_run(agreement.notice)
    notice_run.italic = True
    notice_run.font.size = Pt(9)

    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


# ------------------------------------------------------------------------ pdf

_PDF_CSS = """
body { font-family: serif; font-size: 11.5pt; line-height: 1.45; color: #111; }
h1 { font-size: 16pt; text-align: center; margin: 0 0 14pt 0; }
p { margin: 0 0 9pt 0; text-align: justify; }
table { width: 100%; margin-top: 16pt; }
td { width: 50%; padding: 26pt 8pt 6pt 0; vertical-align: top; font-size: 11pt; }
.notice { font-size: 8.5pt; font-style: italic; color: #444; margin-top: 18pt; }
"""


def to_html(agreement: RenderedAgreement) -> str:
    """The agreement as simple HTML (the source of the PDF)."""
    escape = html.escape
    parts = [f"<h1>{escape(agreement.title)}</h1>", f"<p>{escape(agreement.preamble)}</p>"]
    for clause in agreement.clauses:
        parts.append(f"<p><b>{clause.number}. {escape(clause.heading)}.</b> {escape(clause.text)}</p>")
    parts.append(f"<p>{escape(agreement.closing)}</p>")

    rows: list[str] = []
    signatures = agreement.signatures
    for start in range(0, len(signatures), 2):
        cells = []
        for signature in signatures[start : start + 2]:
            detail = (
                escape(signature.name)
                if signature.name
                else "Name: ______________________<br/>CNIC: ______________________"
            )
            cells.append(f"<td>______________________________<br/><b>{escape(signature.role)}</b><br/>{detail}</td>")
        rows.append(f"<tr>{''.join(cells)}</tr>")
    parts.append(f"<table>{''.join(rows)}</table>")
    parts.append(f'<p class="notice">{escape(agreement.notice)}</p>')
    return "".join(parts)


def to_pdf(agreement: RenderedAgreement) -> bytes:
    import pymupdf

    story = pymupdf.Story(html=to_html(agreement), user_css=_PDF_CSS)
    page = pymupdf.paper_rect("a4")
    content = page + (56, 56, -56, -56)  # 2 cm margins

    out = io.BytesIO()
    writer = pymupdf.DocumentWriter(out)
    more = True
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(content)
        story.draw(device)
        writer.end_page()
    writer.close()
    return out.getvalue()


def export(agreement: RenderedAgreement, fmt: str) -> tuple[bytes, str]:
    """(file bytes, MIME type) for `fmt` in EXPORT_FORMATS."""
    if fmt == "docx":
        return to_docx(agreement), DOCX_MIME
    if fmt == "pdf":
        return to_pdf(agreement), PDF_MIME
    raise ValueError(f"unsupported export format: {fmt}")
