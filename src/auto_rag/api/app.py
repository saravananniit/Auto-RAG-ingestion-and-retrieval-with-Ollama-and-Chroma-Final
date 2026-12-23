"""FastAPI app.  Run from the project root:
    uv run auto-rag-api
"""
import json
import os
from pathlib import Path

import ollama
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from auto_rag import config
from auto_rag.retrieval import answer, finder

app = FastAPI(title="Auto RAG retrieval")


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    source: str | None = None
    model: str | None = None
    top_k: int = Field(default=config.TOP_K, ge=1, le=10)


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/status")
def status():
    result = {"chunks": 0, "files": [], "models": [], "default_model": config.LLM_MODEL, "errors": []}
    try:
        col = finder.client().get_collection(config.COLLECTION, embedding_function=None)
        metas = col.get(include=["metadatas"])["metadatas"]
        result["chunks"] = len(metas)
        result["files"] = sorted({m["source"] for m in metas})
    except Exception as exc:
        result["errors"].append(f"Chroma: {exc}")
    try:
        names = [m.model for m in ollama.Client(host=config.OLLAMA_HOST).list().models]
        result["models"] = [n for n in names if "embed" not in n]
    except Exception as exc:
        result["errors"].append(f"Ollama: {exc}")
    return result


@app.post("/api/ask")
def ask(body: Ask):
    """Streams one JSON object per line: sources, then answer tokens, then done."""
    def line(**data):
        return json.dumps(data) + "\n"

    def run():
        try:
            docs = finder.find(body.question, body.source, body.top_k)
            yield line(type="sources", items=[{"text": d.page_content, **d.metadata} for d in docs])
            if not docs:
                yield line(type="token", text="No documents found. Add files to data/ first.")
            else:
                for piece in answer.stream_answer(body.question, docs, body.model):
                    yield line(type="token", text=piece)
            yield line(type="done")
        except Exception as exc:
            yield line(type="error", text=f"{type(exc).__name__}: {exc}")

    return StreamingResponse(run(), media_type="application/x-ndjson")


def main():
    uvicorn.run(app, host=os.getenv("API_HOST", "127.0.0.1"), port=int(os.getenv("API_PORT", "8001")))


if __name__ == "__main__":
    main()
