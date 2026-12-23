"""Ingestion pipeline: hash check -> parse -> chunk -> embed -> upsert.

Run once (manual or cron):  uv run auto-rag-ingest
Run automatically:          uv run auto-rag-watch
"""
import hashlib
import sqlite3
import time
from contextlib import closing

import chromadb
import ollama

from auto_rag import config
from auto_rag.ingestion import chunker, loaders

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    source TEXT PRIMARY KEY, file_hash TEXT, fingerprint TEXT, chunk_count INTEGER,
    status TEXT, error TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY, source TEXT, chunk_index INTEGER, chunk_type TEXT, page INTEGER,
    section TEXT, chars INTEGER, content TEXT);
CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(source, chunk_index);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY, source TEXT, action TEXT, added INTEGER, kept INTEGER,
    removed INTEGER, seconds REAL, run_at TEXT DEFAULT (datetime('now','localtime')));
CREATE INDEX IF NOT EXISTS idx_files_hash   ON files(file_hash);
CREATE INDEX IF NOT EXISTS idx_files_status ON files(status);
CREATE INDEX IF NOT EXISTS idx_runs_source  ON runs(source, run_at);
"""

# If any of these settings change, every file is processed again.
FINGERPRINT = f"{config.EMBED_MODEL}|{config.CHUNK_SIZE}|{config.CHUNK_OVERLAP}|{config.TABLE_CHUNK_SIZE}"


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def manifest():
    db = sqlite3.connect(config.MANIFEST_DB, timeout=30)
    db.executescript(SCHEMA)
    return db


def get_collection():
    client = chromadb.HttpClient(host=config.CHROMA_HOST, port=config.CHROMA_PORT)
    return client.get_or_create_collection(
        config.COLLECTION,
        configuration={"hnsw": {"space": "cosine"}},  # vector index settings
        embedding_function=None,                      # we embed with Ollama ourselves
    )


def embed(texts):
    client = ollama.Client(host=config.OLLAMA_HOST)
    vectors = []
    for i in range(0, len(texts), config.EMBED_BATCH):
        # nomic-embed-text expects this prefix on stored text.
        # Later, in retrieval, prefix the question with "search_query: ".
        batch = [f"search_document: {t}" for t in texts[i:i + config.EMBED_BATCH]]
        vectors.extend(client.embed(model=config.EMBED_MODEL, input=batch)["embeddings"])
    return vectors


def stored_ids(col, source):
    return set(col.get(where={"source": source}, include=[])["ids"])


def record(db, source, file_hash, count, status, error=""):
    db.execute(
        "INSERT OR REPLACE INTO files VALUES (?,?,?,?,?,?,datetime('now','localtime'))",
        (source, file_hash, FINGERPRINT, count, status, error))


def save_chunk_rows(db, source, ids=(), chunks=()):
    """One row per chunk, a readable copy of what is in Chroma."""
    db.execute("DELETE FROM chunks WHERE source=?", (source,))
    db.executemany(
        "INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?)",
        [(cid, source, n, c["chunk_type"], c["page"], c["section"], len(c["text"]), c["text"])
         for n, (cid, c) in enumerate(zip(ids, chunks))])


def log_run(db, source, action, added=0, kept=0, removed=0, seconds=0.0):
    db.execute("INSERT INTO runs (source, action, added, kept, removed, seconds) VALUES (?,?,?,?,?,?)",
               (source, action, added, kept, removed, round(seconds, 2)))
    print(f"  {action:9} {source}  added={added} kept={kept} removed={removed} {seconds:.2f}s")


def ingest_file(path, source, col, db):
    started = time.time()
    data = path.read_bytes()          # hash and parse the very same bytes
    file_hash = sha(data)
    old_ids = stored_ids(col, source)
    row = db.execute("SELECT file_hash, fingerprint, status, chunk_count FROM files WHERE source=?",
                     (source,)).fetchone()
    rows_saved = db.execute("SELECT COUNT(*) FROM chunks WHERE source=?", (source,)).fetchone()[0]
    if row == (file_hash, FINGERPRINT, "ok", len(old_ids)) and rows_saved == len(old_ids):
        return "unchanged"

    chunks = chunker.chunk(loaders.load(path.suffix.lower(), data))

    # ID comes from the content, so an unchanged chunk keeps its ID and is not re-embedded.
    seen, ids, metas = {}, [], []
    for index, c in enumerate(chunks):
        key = sha(f"{source}|{config.EMBED_MODEL}|{c['page']}|{c['text']}")
        seen[key] = seen.get(key, 0) + 1
        ids.append(f"{key[:24]}-{seen[key]}")
        meta = {k: v for k, v in c.items() if k != "text"}
        meta.update(source=source, file_type=path.suffix.lower().lstrip("."),
                    file_hash=file_hash, chunk_index=index)
        metas.append(meta)

    new = [i for i, cid in enumerate(ids) if cid not in old_ids]
    kept = [i for i, cid in enumerate(ids) if cid in old_ids]
    stale = list(old_ids - set(ids))

    # Embed first: if Ollama fails, the old data stays untouched.
    vectors = embed([chunks[i]["text"] for i in new]) if new else []

    step = 1000
    for s in range(0, len(new), step):
        part = new[s:s + step]
        col.upsert(ids=[ids[i] for i in part], embeddings=vectors[s:s + step],
                   documents=[chunks[i]["text"] for i in part],
                   metadatas=[metas[i] for i in part])
    for s in range(0, len(kept), step):
        part = kept[s:s + step]
        col.update(ids=[ids[i] for i in part], metadatas=[metas[i] for i in part])
    if stale:
        col.delete(ids=stale)

    action = "modified" if row else "new"
    save_chunk_rows(db, source, ids, chunks)
    record(db, source, file_hash, len(ids), "ok")
    log_run(db, source, action, len(new), len(kept), len(stale), time.time() - started)
    return action


def list_files():
    return {
        p.relative_to(config.DATA_DIR).as_posix(): p
        for p in sorted(config.DATA_DIR.rglob("*"))
        if p.is_file() and p.suffix.lower() in config.SUPPORTED
        and not p.name.startswith(("~$", "."))
    }


def sync():
    """Make Chroma match the data folder. Safe to run as often as you like."""
    config.DATA_DIR.mkdir(exist_ok=True)
    col = get_collection()
    files = list_files()
    failed = 0
    with closing(manifest()) as db:
        for source, path in files.items():
            try:
                with db:
                    ingest_file(path, source, col, db)
            except Exception as exc:  # one bad file must not stop the others
                failed += 1
                with db:
                    # keep the old hash and count: the old chunks are still in Chroma
                    prev = db.execute("SELECT file_hash, chunk_count FROM files WHERE source=?",
                                      (source,)).fetchone() or ("", 0)
                    record(db, source, *prev, "error", f"{type(exc).__name__}: {exc}")
                print(f"  ERROR     {source}: {exc}")

        # files removed or renamed in the folder
        for (source,) in db.execute("SELECT source FROM files").fetchall():
            if source not in files:
                with db:
                    old = stored_ids(col, source)
                    if old:
                        col.delete(ids=list(old))
                    db.execute("DELETE FROM files WHERE source=?", (source,))
                    save_chunk_rows(db, source)  # no chunks given = just delete
                    log_run(db, source, "deleted", removed=len(old))
    return failed


def main():
    print(f"Syncing {config.DATA_DIR}")
    raise SystemExit(1 if sync() else 0)


if __name__ == "__main__":
    main()
