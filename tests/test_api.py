import json

from fastapi.testclient import TestClient
from langchain_core.documents import Document

from auto_rag.api import app as api

client = TestClient(api.app)


def events(response):
    return [json.loads(line) for line in response.text.splitlines()]


def test_home_page_is_served():
    assert "Ask your documents" in client.get("/").text


def test_ask_streams_sources_tokens_done(monkeypatch):
    doc = Document(page_content="12 casual leaves", metadata={"source": "hr_policy.md"})
    monkeypatch.setattr(api.finder, "find", lambda *a: [doc])
    monkeypatch.setattr(api.answer, "stream_answer", lambda *a: iter(["Twelve ", "[1]"]))
    got = events(client.post("/api/ask", json={"question": "casual leaves?"}))
    assert [e["type"] for e in got] == ["sources", "token", "token", "done"]


def test_backend_error_is_reported(monkeypatch):
    def broken(*a):
        raise ConnectionError("no chroma")

    monkeypatch.setattr(api.finder, "find", broken)
    [event] = events(client.post("/api/ask", json={"question": "anything"}))
    assert event["type"] == "error"


def test_input_is_validated():
    assert client.post("/api/ask", json={"question": "a"}).status_code == 422
    assert client.post("/api/ask", json={"question": "ok?", "top_k": 99}).status_code == 422
