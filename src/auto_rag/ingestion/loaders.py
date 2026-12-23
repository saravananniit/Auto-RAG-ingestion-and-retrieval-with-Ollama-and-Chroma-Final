"""Parse: file bytes -> list of (page_number, markdown_text). Page 0 = no pages."""
import csv
import io

import pymupdf


def _md_table(rows):
    rows = [[" ".join(str(c or "").split()).replace("|", "/") for c in r] for r in rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    # PDF table detection can add columns that are empty in every row: drop them
    keep = [i for i in range(width) if any(r[i] for r in rows)]
    rows = [[r[i] for i in keep] for r in rows]
    width = len(keep)
    lines = ["| " + " | ".join(r) + " |" for r in rows]
    lines.insert(1, "|" + " --- |" * width)
    return "\n".join(lines)


def _pdf(data):
    pages = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for number, page in enumerate(doc, start=1):
            tables = page.find_tables().tables
            boxes = [pymupdf.Rect(t.bbox) for t in tables]
            parts = [(box.y0, _md_table(t.extract())) for t, box in zip(tables, boxes)]
            for x0, y0, x1, y1, text, _, kind in page.get_text("blocks"):
                centre = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
                # skip images, and text that is already inside a table
                if kind == 0 and not any(centre in box for box in boxes):
                    parts.append((y0, text.strip()))
            body = "\n\n".join(t for _, t in sorted(parts, key=lambda p: p[0]) if t)
            pages.append((number, body))
    return pages


def load(suffix, data):
    if suffix == ".pdf":
        return _pdf(data)
    text = data.decode("utf-8-sig", errors="replace")
    if suffix == ".csv":
        return [(0, _md_table(list(csv.reader(io.StringIO(text)))))]
    return [(0, text)]
