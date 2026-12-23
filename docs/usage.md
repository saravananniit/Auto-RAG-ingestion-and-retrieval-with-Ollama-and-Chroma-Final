# Usage and API

## Database commands

Keep the Chroma server running.

| Command (`uv run auto-rag-db ...`) | Shows |
|---|---|
| `summary` | Totals by file and type, index settings |
| `files` | One row per file: hash, chunk count, status, error |
| `rows [file]` | Chunk rows from `ingest.db` |
| `runs` | Last 20 pipeline actions |
| `chunks <file>` | A file's chunks from Chroma |
| `tables` | Table chunks only |
| `show <id>` | One chunk: text, metadata, vector size |
| `verify` | Manifest against Chroma |
| `internals` | Chroma's own SQLite tables and indexes |

## HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Web page |
| GET | `/api/status` | Chunk count, files, available models, errors |
| POST | `/api/ask` | Streamed answer |

`POST /api/ask` body:

| Field | Type | Rules |
|---|---|---|
| `question` | string | 2 to 1000 characters |
| `source` | string or null | Limit to one file |
| `model` | string or null | Ollama model, default `llama3.2` |
| `top_k` | integer | 1 to 10, default 4 |

```bash
curl -N -X POST http://localhost:8001/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How many casual leaves per year?"}'
```

PowerShell users: use `curl.exe` and escape the quotes, or use the page at `/docs`.

The response is NDJSON, one object per line:

| `type` | Payload |
|---|---|
| `sources` | `items`: chunks with text, metadata, `meaning_rank`, `keyword_rank` |
| `token` | `text`: a piece of the answer |
| `done` | end of answer |
| `error` | `text`: what failed (the HTTP status is still 200) |

## Walkthrough

With the Chroma server and watcher running:

| Step | Do this | Expect |
|---|---|---|
| 1 | Start the watcher on an empty database | `new` for each sample file |
| 2 | In `data/hr_policy.md` change `two days` to `three days` | `modified added=1 kept=2 removed=1` |
| 3 | Save a file without changes | `sync` only |
| 4 | Rename a file | `new` for the new name, `deleted` for the old |
| 5 | Delete a file | `deleted`, chunks removed |
| 6 | Stop Ollama, edit a file | `ERROR`, old chunks kept, retry every 15 s |

Then restore the sample file with `git checkout data/`.

Questions to try: *How many sick leaves per year?*, *What is the unit price of IT-013?*, and one that is not in the
documents (the model is instructed to say it does not know).
