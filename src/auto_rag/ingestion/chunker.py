"""Hybrid chunking:
1. split by markdown headings (keeps sections together)
2. tables: kept whole; large ones split by rows with the header repeated
3. other text: recursive character splitting
"""
from itertools import groupby

from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from auto_rag import config

headers = MarkdownHeaderTextSplitter([("#", "h1"), ("##", "h2"), ("###", "h3")])
recursive = RecursiveCharacterTextSplitter(
    chunk_size=config.CHUNK_SIZE,
    chunk_overlap=config.CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
)


def _is_table_line(line):
    return line.lstrip().startswith("|")


def _split_table(lines):
    head, rows = lines[:2], lines[2:]
    group, start = [], 1
    for number, row in enumerate(rows, start=1):
        if group and len("\n".join(head + group + [row])) > config.TABLE_CHUNK_SIZE:
            yield "\n".join(head + group), start, number - 1
            group, start = [], number
        group.append(row)
    yield "\n".join(head + group), start, len(rows)


def chunk(pages):
    """Return a list of dicts: text, chunk_type, section, page, (row_start, row_end)."""
    out = []
    for page, markdown in pages:
        for section in headers.split_text(markdown):
            title = " > ".join(section.metadata.values())
            for is_table, group in groupby(section.page_content.split("\n"), _is_table_line):
                lines = list(group)
                base = {"section": title, "page": page}
                if is_table and len(lines) > 2:
                    for text, first, last in _split_table(lines):
                        out.append({**base, "text": text, "chunk_type": "table",
                                    "row_start": first, "row_end": last})
                else:
                    for text in recursive.split_text("\n".join(lines)):
                        out.append({**base, "text": text, "chunk_type": "text"})
    # put the heading path on top of each chunk so it keeps its context
    for c in out:
        if c["section"]:
            c["text"] = f"{c['section']}\n\n{c['text']}"
    return out
