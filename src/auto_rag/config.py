"""All settings in one place, shared by ingestion and retrieval.

Connection settings and model names can be overridden with environment variables
(see .env.example). Everything else is changed here.
"""
import os
from pathlib import Path

# Project root. Set AUTO_RAG_HOME if the package is not installed in editable mode.
BASE = Path(os.getenv("AUTO_RAG_HOME", Path(__file__).resolve().parents[2]))
DATA_DIR = BASE / "data"            # "upload" = copy a file into this folder
MANIFEST_DB = BASE / "ingest.db"    # tracking tables (hash, status, run log)
CHROMA_DIR = BASE / "chroma_store"  # must match: chroma run --path ./chroma_store

# ---- Vector database ----
CHROMA_HOST = os.getenv("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
COLLECTION = os.getenv("CHROMA_COLLECTION", "auto_rag_docs")

# ---- Models ----
OLLAMA_HOST = os.getenv("OLLAMA_HOST_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.2")   # default answer model

# ---- Ingestion ----
EMBED_BATCH = 32
CHUNK_SIZE = 1000       # characters, for normal text
CHUNK_OVERLAP = 150
TABLE_CHUNK_SIZE = 1500 # bigger tables are split by rows, header repeated
DEBOUNCE_SECONDS = 2    # wait for the file to stop changing
SUPPORTED = {".txt", ".md", ".pdf", ".csv"}

# ---- Retrieval ----
FETCH_K = 10            # candidates from each finder
TOP_K = 4               # chunks given to the LLM
VECTOR_WEIGHT, KEYWORD_WEIGHT = 0.6, 0.4
