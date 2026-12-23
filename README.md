# Auto RAG: ingestion and retrieval with Ollama and Chroma

A local, zero-cost Retrieval-Augmented Generation (RAG) project. Copy a document into `data/`, it is indexed
automatically, and you can ask questions about it in a web page. Models and data stay on your machine.

**Supported files:** `.txt`, `.md`, `.csv`, `.pdf` (text-based, not scanned)

## Contents

1. [Tech stack](#1-tech-stack)
2. [End-to-end flow](#2-end-to-end-flow)
3. [Worked example](#3-worked-example)
4. [Project structure](#4-project-structure)
5. [File-wise explanation](#5-file-wise-explanation)
6. [How to run](#6-how-to-run)
7. [Test the flow](#7-test-the-flow)
8. [API](#8-api)
9. [Configuration](#9-configuration)
10. [Troubleshooting](#10-troubleshooting)
11. [Limitations](#11-limitations)

## 1. Tech stack

| Part | Tool |
|---|---|
| Language and packages | Python 3.13, uv |
| Embedding model | Ollama `nomic-embed-text` |
| Answer model | Ollama `llama3.2` |
| Vector database | Chroma |
| Tracking database | SQLite |
| Chunking and retrieval | LangChain, BM25 (`rank-bm25`) |
| PDF parsing | PyMuPDF |
| File watching | watchdog |
| API and web page | FastAPI, uvicorn, HTML |

## 2. End-to-end flow

```mermaid
flowchart TD
    subgraph ING["Part 1: Ingestion"]
        A["File added, changed or deleted in data/"] --> B["watcher.py"]
        B --> C["pipeline.py: has the file changed?"]
        C --> D["loaders.py: read text and tables"]
        D --> E["chunker.py: cut into chunks"]
        E --> F["Ollama: embed new chunks"]
        F --> G[("Chroma")]
        C --> H[("ingest.db")]
    end
    subgraph RET["Part 2: Retrieval"]
        Q["Question in web page"] --> R["app.py"]
        R --> S["finder.py: meaning search + keyword search"]
        S --> T["answer.py: Ollama LLM"]
        T --> U["Answer with sources"]
    end
    G --> S
```

### Ingestion, step by step

| Step | What happens | File |
|---|---|---|
| 1. Trigger | A change in `data/` is noticed; it waits 2 quiet seconds | `watcher.py` |
| 2. Check | The SHA-256 hash, settings and chunk count are compared; unchanged files are skipped | `pipeline.py` |
| 3. Parse | Text and tables are read | `loaders.py` |
| 4. Chunk | Split by headings, then tables, then recursive text splitting | `chunker.py` |
| 5. Embed | Only new or changed chunks become vectors | `pipeline.py` |
| 6. Store | New chunks are saved, old ones removed | `pipeline.py` |
| 7. Track | File status, chunk copies and run history are recorded | `pipeline.py` |

A deleted file skips steps 2 to 5: its chunks are removed.

### Retrieval, step by step

| Step | What happens | File |
|---|---|---|
| 1. Ask | The page sends the question to `POST /api/ask` | `index.html`, `app.py` |
| 2. Meaning search | The question is embedded and Chroma returns the 10 closest chunks | `finder.py` |
| 3. Keyword search | BM25 returns up to 10 chunks with matching words or codes | `finder.py` |
| 4. Merge | Both rankings are fused (weights 0.6 and 0.4); the top 4 are kept | `finder.py` |
| 5. Answer | The LLM is told to answer only from those chunks and cite them | `answer.py` |
| 6. Display | Sources appear first, then the answer streams in | `app.py`, `index.html` |

## 3. Worked example

**Ingestion.** `data/hr_policy.md` becomes 3 chunks: the leave text, the leave table and the work-from-home rule.

Change `two days` to `three days` and save:

```text
modified  hr_policy.md  added=1 kept=2 removed=1
```

Only the edited chunk is embedded again.

**Retrieval.** You ask *"How many casual leaves per year?"*. The leave table and related chunks are found, and the model
answers from them with a source number such as `[1]`. The exact wording depends on the model.

## 4. Project structure

```text
.
├── src/auto_rag/
│   ├── __init__.py
│   ├── config.py
│   ├── ingestion/
│   │   ├── watcher.py
│   │   ├── pipeline.py
│   │   ├── loaders.py
│   │   └── chunker.py
│   ├── retrieval/
│   │   ├── finder.py
│   │   └── answer.py
│   ├── api/
│   │   ├── app.py
│   │   └── static/index.html
│   └── tools/dbcli.py
├── data/                  sample documents
├── tests/                 automated tests
├── docs/                  extra reference pages
├── .github/workflows/     CI
├── .env.example
├── pyproject.toml
└── uv.lock
```

Created when you run it, and not committed: `chroma_store/` (vector database) and `ingest.db` (tracking database).

## 5. File-wise explanation

Suggested reading order: `config.py` → `watcher.py` → `pipeline.py` → `loaders.py` → `chunker.py` → `finder.py` →
`answer.py` → `app.py`.

### Settings: `src/auto_rag/config.py`

Holds all paths, hosts, model names, chunk sizes and search weights. Both ingestion and retrieval import it, so they
always use the same database and embedding model.

### Ingestion: `src/auto_rag/ingestion/`

**`watcher.py`**: the automatic trigger.

| Item | Job |
|---|---|
| `Changes` | Records when a sync is due after a file event |
| `main()` | Syncs once at startup, then after each change; retries every 15 seconds on failure |

**`pipeline.py`**: the manager of ingestion.

| Function | Job |
|---|---|
| `sync()` | Makes Chroma match the `data/` folder |
| `ingest_file()` | Hash check, parse, chunk, embed, store for one file |
| `embed()` | Calls Ollama in batches of 32 |
| `get_collection()` | Connects to Chroma, creating the collection if needed |
| `manifest()` | Opens `ingest.db` and creates its tables |
| `record()`, `save_chunk_rows()`, `log_run()` | Write the `files`, `chunks` and `runs` tables |

Each chunk ID is built from its content, so an unchanged chunk keeps its ID. Embedding happens before writing, so if
Ollama is down the old data stays.

**`loaders.py`**: `load()` returns `(page, text)` pairs. Tables from CSV and PDF files become markdown tables.

**`chunker.py`**: `chunk()` does the hybrid chunking.

| Rule | Detail |
|---|---|
| Headings | Split at `#`, `##`, `###`; the heading path is added to each chunk |
| Tables | Kept whole up to 1500 characters, then split by rows with the header repeated |
| Other text | Recursive splitting, 1000 characters with 150 overlap |

### Retrieval: `src/auto_rag/retrieval/`

**`finder.py`**: hybrid search. It only reads the database.

| Function | Job |
|---|---|
| `vector_search()` | Finds chunks by meaning |
| `keyword_search()` | Finds chunks by exact words using BM25 |
| `find()` | Merges both lists with Reciprocal Rank Fusion |

**`answer.py`**: holds the prompt. `stream_answer()` sends the chunks and question to the LLM and returns the answer
piece by piece.

### API and web page: `src/auto_rag/api/`

**`app.py`**: the FastAPI server, with the routes `/`, `/api/status` and `/api/ask`.

**`static/index.html`**: the question box, file and model selectors, streamed answer and source cards.

### Tools: `src/auto_rag/tools/dbcli.py`

Commands to look inside the databases (see [section 7](#7-test-the-flow)).

### Other files

| File | Job |
|---|---|
| `__init__.py` (in each folder) | Marks the folder as a Python package |
| `tests/` | Tests for loaders, chunker, pipeline, finder and API; no Ollama or Chroma server needed |
| `data/` | `hr_policy.md`, `employee_handbook.txt`, `price_list.csv` |
| `pyproject.toml` | Dependencies and the four run commands |
| `uv.lock` | Exact dependency versions |
| `.python-version` | Python version used by uv |
| `.env.example` | Optional environment variables |
| `.gitignore`, `.gitattributes` | What Git skips, and line endings |
| `.github/workflows/ci.yml` | Runs lint and tests on pushes to `main` and on pull requests |
| `CONTRIBUTING.md`, `CHANGELOG.md` | Team workflow and change history |

## 6. How to run

### Prerequisites

Install [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com). Ollama must be
running (the desktop app, or `ollama serve`).

### Setup, once

```bash
git clone <your-repository-url>
cd <your-repository-folder>

uv sync
ollama pull nomic-embed-text
ollama pull llama3.2
```

### Start, every time

Open three terminals in the project folder.

| Terminal | Command | What it does |
|---|---|---|
| 1 | `uv run chroma run --path ./chroma_store --port 8000` | Starts the vector database |
| 2 | `uv run auto-rag-watch` | Indexes files automatically |
| 3 | `uv run auto-rag-api` | Starts the web page |

Open <http://localhost:8001>. API test page: <http://localhost:8001/docs>.

**Without the watcher:** `uv run auto-rag-ingest` does one sync. Do not run both at the same time.

**Stop:** press `Ctrl+C` in each terminal.

## 7. Test the flow

On a fresh clone, the watcher should show `new` for the three sample files, 11 chunks in total.

| Step | Do this | Expect |
|---|---|---|
| 1 | Change `two days` to `three days` in `data/hr_policy.md` | `added=1 kept=2 removed=1` |
| 2 | Copy your own document into `data/` | `new` |
| 3 | Delete that document | `deleted` |
| 4 | Ask *"What is the unit price of IT-013?"* | An answer with a source |
| 5 | Ask something not in the documents | The model should say it does not know |

Database commands, run in a fourth terminal:

| Command | Shows |
|---|---|
| `uv run auto-rag-db summary` | Total chunks by file and type |
| `uv run auto-rag-db files` | One row per file |
| `uv run auto-rag-db rows` | One row per chunk |
| `uv run auto-rag-db runs` | History |
| `uv run auto-rag-db chunks hr_policy.md` | Chunks of one file |
| `uv run auto-rag-db tables` | Table chunks |
| `uv run auto-rag-db show <id>` | One chunk in detail |
| `uv run auto-rag-db verify` | Tracking table against Chroma |
| `uv run auto-rag-db internals` | Chroma's own tables |

Run the automated tests with `uv run pytest`, and lint with `uv run ruff check .`.

## 8. API

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Web page |
| GET | `/api/status` | Chunk count, files, models, errors |
| POST | `/api/ask` | Streamed answer |

```json
{"question": "How many casual leaves per year?", "source": null, "model": null, "top_k": 4}
```

The response is one JSON object per line, with `type` set to `sources`, `token`, `done` or `error`.

## 9. Configuration

Defaults work as they are. To override them, copy `.env.example` to `.env` and run, for example,
`uv run --env-file .env auto-rag-api`.

Chunk sizes and search weights are in `config.py`. Restart the watcher and API after a change. To switch to an
embedding model with a different vector size, use a new `CHROMA_COLLECTION` or reset the database.

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| Connection error | Check that Ollama and Chroma are running |
| `model not found` | Run the two `ollama pull` commands |
| A file shows `ERROR` | `uv run auto-rag-db files` shows the reason |
| PDF gives no chunks | It is likely scanned; OCR is not included |
| Start clean | Stop everything, delete `chroma_store/` and `ingest.db` |

## 11. Limitations

This is a proof of concept for local use.

- No login or access control; keep the API on `127.0.0.1`.
- Keyword search reads the whole collection for every question, so it will not scale to large volumes.
- No OCR, and PDF headings are not detected.
- A broken file is retried every 15 seconds while the watcher runs.
- No automated evaluation of answer quality.
- No licence file yet. PyMuPDF is AGPL / commercial dual licensed.