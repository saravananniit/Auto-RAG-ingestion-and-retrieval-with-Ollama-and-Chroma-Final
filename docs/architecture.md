# Architecture

## Components

| Module | Responsibility |
|---|---|
| `config.py` | Single source of settings for both pipelines |
| `ingestion/watcher.py` | Debounces file system events and calls `sync()` |
| `ingestion/pipeline.py` | Makes Chroma match `data/` |
| `ingestion/loaders.py` | Returns `(page, markdown)` pairs |
| `ingestion/chunker.py` | Returns chunks with type, section, page and row range |
| `retrieval/finder.py` | Vector + keyword search, rank fusion |
| `retrieval/answer.py` | Builds the prompt and streams the answer |
| `api/app.py` | HTTP layer and web page |
| `tools/dbcli.py` | Read-only inspection |

## Ingestion flow

```mermaid
flowchart TD
    A[File event] --> B[Wait 2 quiet seconds]
    B --> C{Hash, settings and chunk count unchanged?}
    C -- yes --> S[Skip]
    C -- no --> D[Parse and chunk]
    D --> E[Embed new chunks only]
    E --> F[Upsert new, refresh metadata of kept, delete stale]
    F --> G[Update ingest.db]
```

A file removed from `data/` has its chunks deleted.

## Chunking

1. Split at markdown headings `#`, `##`, `###`. The heading path is prefixed to each chunk.
2. Tables stay whole up to `TABLE_CHUNK_SIZE`; larger ones split between rows, with the header repeated.
3. Other text is split recursively (paragraph, line, sentence, word) to `CHUNK_SIZE` with `CHUNK_OVERLAP`.

Sizes are in characters. The heading prefix is extra.

## Retrieval flow

```mermaid
flowchart TD
    Q[Question] --> V[Vector search, top 10]
    Q --> K[BM25 keyword search, top 10]
    V --> R[Weighted Reciprocal Rank Fusion, 0.6 / 0.4]
    K --> R
    R --> T[Top 4 chunks] --> L[LLM answers with citations]
```

Retrieval never writes to the database.

## Storage

| Store | Owner | Holds |
|---|---|---|
| `chroma_store/` | Chroma server | Text, vectors, metadata; HNSW index with cosine distance |
| `ingest.db` : `files` | Pipeline | Hash, settings fingerprint, chunk count, status, error |
| `ingest.db` : `chunks` | Pipeline | Readable copy of each chunk |
| `ingest.db` : `runs` | Pipeline | History of actions |

Chunk metadata: `source`, `file_type`, `file_hash`, `chunk_index`, `chunk_type`, `section`, `page`, and
`row_start` / `row_end` for tables.

## Design decisions

| Decision | Reason |
|---|---|
| Content-based chunk IDs | Unchanged chunks keep their ID and are not embedded again |
| Embed before writing | If Ollama is down, the previously indexed data stays intact |
| Separate manifest database | Chroma stores chunks; file state and history need their own place |
| `search_document:` / `search_query:` prefixes | Required by `nomic-embed-text` for good retrieval |
| Hybrid search | Keyword search catches exact codes and names that vector search can miss |
| Per-file error handling | One bad file does not stop the others; the watcher retries |
