# Contributing

```bash
uv sync
uv run ruff check .
uv run pytest
```

- Work on a branch and open a pull request.
- Keep settings in `config.py`.
- Add or update tests with behaviour changes. Tests must not need Ollama or a Chroma server.
- Commit `uv.lock` when dependencies change.
- Never commit private documents, `.env`, `chroma_store/` or `*.db`.
