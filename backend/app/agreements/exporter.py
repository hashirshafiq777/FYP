"""The rendered agreement -> a Word file or a PDF (design sections 8 and 14).

Both are built from the same `RenderedAgreement` the preview shows, so the file
says exactly what the screen said (R6.2). No new dependency: python-docx and
PyMuPDF are already used by the document-upload module.

Signatures drawn on screen are placed above the signer's line, and the record
of who accepted and signed, and when, is printed at the end (R12.3, R13.3).
"""

from __future__ import annotations

import html
import io
import re
from dataclasses import dataclass, field
from datetime import datetime

from app.agreements.renderer import SIGNATURE_NOTICE, RenderedAgreement

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MIME = "application/pdf"
EXPORT_FORMATS = {"docx": DOCX_MIME, "pdf": PDF_MIME}

_BLANK_LINE = "______________________________"


@dataclass
class SignatureImage:
    name: str
    png: bytes
    signed_at: datetime


@dataclass
class Signing:
    """Who has signed and consented. Empty for a plain draft."""

    signatures: dict[str, SignatureImage] = field(default_factory=dict)
    consents: dict[str, datetime] = field(default_factory=dict)
    status: str = "draft"


def safe_filename(title: str, extension: str) -> str:
    """ASCII letters, digits and hyphens only (R6.3)."""
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()[:80]
    return f"{slug or 'agreement'}.{extension}"


def _when(moment: datetime) -> str:
    return f"{moment.day} {moment.strftime('%B %Y')} at {moment.strftime('%H:%M')} UTC"


def _label(agreement: RenderedAgreement, role: str) -> str:
    return next((s.label for s in agreement.signatures if s.role == role), role)


def record_lines(agreement: RenderedAgreement, signing: Signing) -> list[str]:
    """The consent and signature record printed at the end of the file."""
    lines: list[str] = []
    for party, when in signing.consents.items():
        lines.append(f"The {_label(agreement, party)} confirmed on {_when(when)} that he or she has read and accepts the terms.")
    for role, signature in signing.signatures.items():
        lines.append(f"{_label(agreement, role)} ({signature.name}): signed electronically on {_when(signature.signed_at)}.")
    if signing.signatures:
        lines.append(SIGNATURE_NOTICE)
    return lines


# ----------------------------------------------------------------------- docx


def to_docx(agreement: RenderedAgreement, signing: Signing | None = None) -> bytes:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt

    signing = signing or Signing()
    document = docx.Document()
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)

    def signature_cell(cell, role: str, label: str, name: str) -> None:
        cell.text = ""
        paragraph = cell.paragraphs[0]
        signed = signing.signatures.get(role)
        if signed:
            paragraph.add_run().add_picture(io.BytesIO(signed.png), width=Inches(1.7))
            paragraph.add_run("\n")
        else:
            paragraph.add_run("\n\n")
        paragraph.add_run(f"{_BLANK_LINE}\n")
        paragraph.add_run(label).bold = True
        shown = signed.name if signed else name
        paragraph.add_run(f"\n{shown}" if shown else "\nName: ______________________\nCNIC: ______________________")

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
        if clause.sign:
            # This clause is signed on its own, directly underneath (R11.2, R11.4).
            table = document.add_table(rows=1, cols=len(clause.sign))
            for index, role in enumerate(clause.sign):
                signature_cell(table.cell(0, index), role, _label(agreement, role), "")

    closing = document.add_paragraph(agreement.closing)
    closing.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # Two signature blocks per row.
    signatures = agreement.signatures
    table = document.add_table(rows=(len(signatures) + 1) // 2, cols=2)
    for index, signature in enumerate(signatures):
        signature_cell(table.cell(index // 2, index % 2), signature.role, signature.label, signature.name)

    for line in [*record_lines(agreement, signing), agreement.notice]:
        note = document.add_paragraph()
        note_run = note.add_run(line)
        note_run.italic = True
        note_run.font.size = Pt(9)

    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


# ------------------------------------------------------------------------ pdf

_PDF_CSS = """
body { font-family: serif; font-size: 11.5pt; line-height: 1.45; color: #111; }
h1 { font-size: 16pt; text-align: center; margin: 0 0 14pt 0; }
p { margin: 0 0 9pt 0; text-align: justify; }
table { width: 100%; margin: 4pt 0 10pt 0; }
td { width: 50%; padding: 6pt 8pt 6pt 0; vertical-align: bottom; font-size: 11pt; }
.gap { margin-top: 14pt; }
.notice { font-size: 8.5pt; font-style: italic; color: #444; margin: 0 0 5pt 0; text-align: left; }
"""


def _signature_html(agreement: RenderedAgreement, signing: Signing, role: str, label: str, name: str) -> str:
    escape = html.escape
    signed = signing.signatures.get(role)
    image = f'<img src="sig-{role}.png" style="width: 130pt"/><br/>' if signed else "<br/><br/>"
    shown = signed.name if signed else name
    detail = escape(shown) if shown else "Name: ______________________<br/>CNIC: ______________________"
    return f"<td>{image}{_BLANK_LINE}<br/><b>{escape(label)}</b><br/>{detail}</td>"


def to_html(agreement: RenderedAgreement, signing: Signing | None = None) -> str:
    """The agreement as simple HTML (the source of the PDF)."""
    signing = signing or Signing()
    escape = html.escape
    parts = [f"<h1>{escape(agreement.title)}</h1>", f"<p>{escape(agreement.preamble)}</p>"]
    for clause in agreement.clauses:
        parts.append(f"<p><b>{clause.number}. {escape(clause.heading)}.</b> {escape(clause.text)}</p>")
        if clause.sign:
            cells = "".join(_signature_html(agreement, signing, role, _label(agreement, role), "") for role in clause.sign)
            parts.append(f"<table><tr>{cells}</tr></table>")
    parts.append(f"<p>{escape(agreement.closing)}</p>")

    rows: list[str] = []
    signatures = agreement.signatures
    for start in range(0, len(signatures), 2):
        cells = "".join(
            _signature_html(agreement, signing, signature.role, signature.label, signature.name)
            for signature in signatures[start : start + 2]
        )
        rows.append(f"<tr>{cells}</tr>")
    parts.append(f'<table class="gap">{"".join(rows)}</table>')
    for line in [*record_lines(agreement, signing), agreement.notice]:
        parts.append(f'<p class="notice">{escape(line)}</p>')
    return "".join(parts)


def to_pdf(agreement: RenderedAgreement, signing: Signing | None = None) -> bytes:
    import pymupdf

    signing = signing or Signing()
    # The drawn signatures are handed to the layout engine as named images.
    archive = pymupdf.Archive()
    for role, signature in signing.signatures.items():
        archive.add(signature.png, f"sig-{role}.png")

    story = pymupdf.Story(html=to_html(agreement, signing), user_css=_PDF_CSS, archive=archive)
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


def export(agreement: RenderedAgreement, fmt: str, signing: Signing | None = None) -> tuple[bytes, str]:
    """(file bytes, MIME type) for `fmt` in EXPORT_FORMATS."""
    if fmt == "docx":
        return to_docx(agreement, signing), DOCX_MIME
    if fmt == "pdf":
        return to_pdf(agreement, signing), PDF_MIME
    raise ValueError(f"unsupported export format: {fmt}")
