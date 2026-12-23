"""Test commands. Keep `chroma run` running while you use them.

uv run auto-rag-db summary            collections, counts, chunk types
uv run auto-rag-db files              tracking table: hash, status, chunk count
uv run auto-rag-db rows [file]        ingest.db chunks table: one row per chunk
uv run auto-rag-db runs               history of every pipeline action
uv run auto-rag-db chunks <file>      chunks of one file
uv run auto-rag-db tables             table chunks only
uv run auto-rag-db show <id>          one chunk: text, metadata, vector size
uv run auto-rag-db verify             tracking table vs Chroma
uv run auto-rag-db internals          Chroma's own SQLite tables and indexes
"""
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing

from auto_rag import config
from auto_rag.ingestion import pipeline


def sql(query, path=config.MANIFEST_DB):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        cur = db.execute(query)
        print(" | ".join(d[0] for d in cur.description))
        for row in cur:
            print(" | ".join(str(v) for v in row))


def show_rows(source=None):
    with closing(pipeline.manifest()) as db:
        rows = db.execute(
            "SELECT source, chunk_index, chunk_type, page, chars, content FROM chunks "
            "WHERE ? IS NULL OR source = ? ORDER BY source, chunk_index", (source, source)).fetchall()
    print("source | chunk | type | page | chars | content")
    for *cols, content in rows:
        print(*cols, " ".join(content.split())[:60], sep=" | ")
    print(f"-- {len(rows)} row(s)")


def show_chunks(where):
    got = pipeline.get_collection().get(where=where, include=["documents", "metadatas"])
    items = sorted(zip(got["ids"], got["documents"], got["metadatas"]),
                   key=lambda x: (x[2]["source"], x[2]["chunk_index"]))
    for cid, doc, m in items:
        preview = " ".join(doc.split())[:90]
        print(f"{cid}  {m['source']} #{m['chunk_index']} {m['chunk_type']:5} {len(doc):5} chars  {preview}")
    print(f"-- {len(items)} chunk(s)")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmd, arg = (argv + [None, None])[:2]
    if cmd == "summary":
        col = pipeline.get_collection()
        metas = col.get(include=["metadatas"])["metadatas"]
        print("collection:", col.name, "| id:", col.id)
        print("total chunks:", col.count())
        print("by file:", dict(Counter(m["source"] for m in metas)))
        print("by type:", dict(Counter(m["chunk_type"] for m in metas)))
        print("index:", col.configuration_json.get("hnsw"))
    elif cmd == "files":
        sql("SELECT source, substr(file_hash,1,12) AS hash, chunk_count, status, updated_at, error FROM files")
    elif cmd == "rows":
        show_rows(arg)
    elif cmd == "runs":
        sql("SELECT * FROM runs ORDER BY id DESC LIMIT 20")
    elif cmd == "chunks" and arg:
        show_chunks({"source": arg})
    elif cmd == "tables":
        show_chunks({"chunk_type": "table"})
    elif cmd == "show" and arg:
        got = pipeline.get_collection().get(ids=[arg], include=["documents", "metadatas", "embeddings"])
        if not got["ids"]:
            sys.exit("id not found")
        vector = got["embeddings"][0]
        print(got["documents"][0])
        print(json.dumps(got["metadatas"][0], indent=2))
        print(f"vector: {len(vector)} dimensions, first 5 = {[round(float(v), 4) for v in vector[:5]]}")
    elif cmd == "verify":
        col = pipeline.get_collection()
        with closing(pipeline.manifest()) as db:
            rows = db.execute("SELECT source, chunk_count, status FROM files").fetchall()
        total = 0
        for source, expected, status in rows:
            actual = len(pipeline.stored_ids(col, source))
            total += actual
            ok = "ERROR" if status != "ok" else "OK" if actual == expected else "MISMATCH"
            print(f"{ok:8} {source}: tracked={expected} chroma={actual} status={status}")
        print("OK" if total == col.count() else "MISMATCH", f"total: {total} of {col.count()} in Chroma")
    elif cmd == "internals":
        path = config.CHROMA_DIR / "chroma.sqlite3"
        if not path.exists():
            sys.exit(f"{path} not found. Start the server with --path ./chroma_store from this folder.")
        print("== tables ==")
        sql("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name", path)
        print("\n== indexes ==")
        sql("SELECT tbl_name, name FROM sqlite_master WHERE type='index' ORDER BY tbl_name", path)
        print("\n== metadata keys stored ==")
        sql("SELECT key, COUNT(*) AS rows FROM embedding_metadata GROUP BY key", path)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
