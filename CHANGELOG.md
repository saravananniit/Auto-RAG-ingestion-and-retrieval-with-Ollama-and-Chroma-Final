# Changelog

## 0.1.0

### Changed
- Reorganised into a `src/auto_rag` package (ingestion, retrieval, api, tools).
- Merged the retrieval settings into one `config.py`.
- Added commands `auto-rag-ingest`, `auto-rag-watch`, `auto-rag-api`, `auto-rag-db`.
- Dependencies are defined only in `pyproject.toml` / `uv.lock`.

### Added
- Environment variable overrides, tests, lint configuration, CI workflow and documentation.

### Removed
- Placeholder `main.py`, duplicate `requirements.txt` files, the old combined README.

The data format is unchanged: an existing `chroma_store/` and `ingest.db` can be reused.
