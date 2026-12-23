# Configuration

## Environment variables

All optional. Copy `.env.example` to `.env` and run with `uv run --env-file .env <command>`.
The file is not read automatically.

| Variable | Default |
|---|---|
| `CHROMA_HOST` | `localhost` |
| `CHROMA_PORT` | `8000` |
| `CHROMA_COLLECTION` | `auto_rag_docs` |
| `OLLAMA_HOST_URL` | `http://localhost:11434` |
| `EMBED_MODEL` | `nomic-embed-text` |
| `LLM_MODEL` | `llama3.2` |
| `API_HOST` | `127.0.0.1` |
| `API_PORT` | `8001` |
| `AUTO_RAG_HOME` | project root (where `data/` and `ingest.db` live) |

`CHROMA_HOST` and `CHROMA_PORT` configure the clients. Start `chroma run` with a matching port.

## Tuning (`src/auto_rag/config.py`)

| Setting | Default | Meaning |
|---|---|---|
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | 1000 / 150 | Text chunk size in characters |
| `TABLE_CHUNK_SIZE` | 1500 | Table size before splitting by rows |
| `EMBED_BATCH` | 32 | Texts per embedding call |
| `DEBOUNCE_SECONDS` | 2 | Quiet time before a sync |
| `FETCH_K` / `TOP_K` | 10 / 4 | Candidates per search / chunks sent to the LLM |
| `VECTOR_WEIGHT` / `KEYWORD_WEIGHT` | 0.6 / 0.4 | Fusion weights |

Restart the watcher after a change. Changing the chunk sizes or embedding model reprocesses every file.

**Changing the embedding model:** a model with a different vector size cannot be written into the existing
collection. Use a new `CHROMA_COLLECTION`, or reset the database (see Troubleshooting).
