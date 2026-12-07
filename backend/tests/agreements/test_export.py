"""Spec task T6: export to Word and PDF (R6.1 to R6.3, R7.1).

The exported files are opened again and their text compared with the preview.
"""

from __future__ import annotations

import io
import unicodedata

import httpx

from app.agreements import exporter, renderer
from app.agreements.templates import get_template
from tests.agreements.test_templates_and_rendering import RENT_VALUES
from tests.test_document_upload import alice  # noqa: F401 - fixture used by name


def _flat(text: str) -> str:
    """Compare text regardless of line wrapping and of typographic ligatures.

    A PDF typesets "first" with a single "fi" glyph; NFKC turns it back into two letters.
    """
    return " ".join(unicodedata.normalize("NFKC", text).split())


def test_docx_and_pdf_say_what_the_preview_says() -> None:
    import docx
    import pymupdf

    rendered = renderer.render(get_template("rent_agreement"), {**RENT_VALUES, "security_deposit": "90000"})

    word = docx.Document(io.BytesIO(exporter.to_docx(rendered)))
    word_text = _flat(" ".join(paragraph.text for paragraph in word.paragraphs))
    cells = _flat(" ".join(cell.text for table in word.tables for row in table.rows for cell in row.cells))

    pdf = pymupdf.open(stream=exporter.to_pdf(rendered), filetype="pdf")
    pdf_text = _flat(" ".join(page.get_text() for page in pdf))

    for text in (word_text, pdf_text):
        assert rendered.title in text
        assert _flat(rendered.preamble) in text
        for clause in rendered.clauses:  # R6.2: every clause, word for word
            assert _flat(clause.text) in text, clause.heading
        assert f"{rendered.clauses[-1].number}. {rendered.clauses[-1].heading}" in text
        assert _flat(rendered.notice) in text  # R7.1

    # Both parties and two witnesses can sign.
    for where in (cells, pdf_text):
        assert "Landlord" in where and "Tenant" in where and "Witness 2" in where and "Ali Raza" in where


def test_file_name_uses_safe_characters_only() -> None:
    assert exporter.safe_filename("Rent Agreement - Ali Raza & Bilal", "pdf") == "rent-agreement-ali-raza-bilal.pdf"
    assert exporter.safe_filename('..\\..\\etc/passwd "x"', "docx") == "etc-passwd-x.docx"
    assert exporter.safe_filename("کرایہ نامہ", "pdf") == "agreement.pdf"  # nothing safe left: a default


async def test_download_routes_return_real_files(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    created = await client.post(
        f"{api}/agreements",
        headers=alice["headers"],
        json={"template_id": "rent_agreement", "title": "Gulshan house", "values": RENT_VALUES},
    )
    agreement_id = created.json()["id"]

    pdf = await client.get(f"{api}/agreements/{agreement_id}/export?format=pdf", headers=alice["headers"])
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["content-disposition"] == 'attachment; filename="gulshan-house.pdf"'
    assert pdf.content.startswith(b"%PDF-")

    word = await client.get(f"{api}/agreements/{agreement_id}/export", headers=alice["headers"])  # docx by default
    assert word.status_code == 200
    assert word.headers["content-disposition"] == 'attachment; filename="gulshan-house.docx"'
    assert word.content.startswith(b"PK")

    assert (
        await client.get(f"{api}/agreements/{agreement_id}/export?format=exe", headers=alice["headers"])
    ).status_code == 422
    assert (await client.get(f"{api}/agreements/{agreement_id}/export")).status_code == 401
