import pymupdf

from auto_rag.ingestion import loaders


def test_csv_becomes_markdown_table():
    [(page, text)] = loaders.load(".csv", b"code,price\nIT-001,107\n")
    assert page == 0
    assert text.splitlines() == ["| code | price |", "| --- | --- |", "| IT-001 | 107 |"]


def test_utf8_bom_is_removed():
    assert loaders.load(".txt", "\ufeffhello".encode()) == [(0, "hello")]


def test_pdf_pages_are_numbered():
    doc = pymupdf.open()
    for word in ("first", "second"):
        doc.new_page().insert_text((72, 72), word)
    pages = loaders.load(".pdf", doc.tobytes())
    assert pages == [(1, "first"), (2, "second")]
