# Troubleshooting

| Symptom | Fix |
|---|---|
| Connection error on ingest or in the page | Check that Ollama and `chroma run` are both running |
| `model not found` | `ollama pull nomic-embed-text` and `ollama pull llama3.2` |
| Edited `config.py`, nothing changed | Restart the watcher and the API |
| A file keeps showing `ERROR` | `uv run auto-rag-db files` shows the message; fix or remove the file |
| PDF produces no chunks | It is probably scanned; OCR is not included |
| Port already in use | Change `API_PORT`, or the Chroma port together with `CHROMA_PORT` |
| `internals` says the database is not found | Start Chroma with `--path ./chroma_store` from the project root |

## Reset

Stop the watcher and Chroma, delete `chroma_store/` and `ingest.db`, then start again.
Delete both: removing only `ingest.db` can leave chunks behind for files you had already removed.
