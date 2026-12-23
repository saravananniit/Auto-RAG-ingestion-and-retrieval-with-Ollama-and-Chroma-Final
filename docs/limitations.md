# Limitations and roadmap

## Current limitations

**Security**
- No authentication, authorisation or rate limiting. Keep the API on `127.0.0.1`.
- Document text is sent to the LLM. The prompt says to treat it as data, which does not fully prevent prompt injection.

**Scale**
- Keyword search loads and re-indexes the whole collection for every question.
- `/api/status` reads all chunk metadata on each call.
- A sync checks every file in `data/`.

**Parsing and chunking**
- No OCR for scanned PDFs.
- PDF headings are not detected, so PDF chunks have no `section`.
- PDF table detection depends on layout; a table across two pages becomes separate chunks.
- In `.txt` files, lines starting with `#` are treated as headings.

**Operations**
- A permanently broken file is retried every 15 seconds while the watcher runs.
- Logging uses `print`.
- No automated evaluation of answer quality.
- Run either the watcher or a manual ingest, not both.

## Suggested roadmap

1. Retrieval and answer evaluation (for example with Ragas) using a fixed question set.
2. Cached or persistent keyword index.
3. Authentication and per-user document access.
4. OCR and layout-aware PDF parsing.
5. Structured logging, retry limits and containerised deployment.
