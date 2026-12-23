"""Shared fixtures. No Ollama or Chroma server is needed to run the tests."""
import uuid

import chromadb
import pytest

from auto_rag import config
from auto_rag.ingestion import pipeline


def fake_vector(text):
    return [float(len(text) % 7 + 1), float(sum(map(ord, text)) % 11 + 1), 1.0]


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Temporary data folder and tracking DB, in-memory Chroma, fake embeddings."""
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "MANIFEST_DB", tmp_path / "ingest.db")
    col = chromadb.EphemeralClient().create_collection(f"test-{uuid.uuid4().hex}", embedding_function=None)
    monkeypatch.setattr(pipeline, "get_collection", lambda: col)
    monkeypatch.setattr(pipeline, "embed", lambda texts: [fake_vector(t) for t in texts])
    return data, col
