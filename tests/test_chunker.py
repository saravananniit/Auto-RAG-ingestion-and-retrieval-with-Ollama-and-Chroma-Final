from auto_rag import config
from auto_rag.ingestion import chunker


def test_heading_path_is_kept():
    [c] = chunker.chunk([(0, "# Policy\n\n## Leave\n\nApply in the portal.")])
    assert c["section"] == "Policy > Leave"
    assert c["text"].startswith("Policy > Leave\n\n")


def test_large_table_is_split_with_header_repeated():
    rows = "\n".join(f"| IT-{n:03} | {'x' * 60} |" for n in range(60))
    chunks = chunker.chunk([(0, f"| code | name |\n| --- | --- |\n{rows}")])
    assert len(chunks) > 1
    assert all(c["chunk_type"] == "table" and c["text"].startswith("| code | name |") for c in chunks)
    assert all(len(c["text"]) <= config.TABLE_CHUNK_SIZE for c in chunks)
    assert chunks[0]["row_start"] == 1 and chunks[-1]["row_end"] == 60
    assert all(a["row_end"] + 1 == b["row_start"] for a, b in zip(chunks, chunks[1:], strict=False))


def test_long_text_is_split():
    chunks = chunker.chunk([(0, "word " * 1000)])
    assert len(chunks) > 1
    assert all(len(c["text"]) <= config.CHUNK_SIZE for c in chunks)
