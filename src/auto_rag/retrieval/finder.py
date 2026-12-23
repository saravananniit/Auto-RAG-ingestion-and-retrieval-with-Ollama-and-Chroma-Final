"""The finder job: hybrid search.
  vector  : finds by meaning      (Chroma + Ollama embeddings)
  keyword : finds by exact words  (BM25: codes, names, numbers)
Both ranked lists are merged with LangChain's Reciprocal Rank Fusion.
"""
import re

import chromadb
from langchain_chroma import Chroma
from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda
from langchain_ollama import OllamaEmbeddings
from rank_bm25 import BM25Plus

from auto_rag import config

STOPWORDS = set("a an and are as at be by can do does for from how i in is it many me my of on or "
                "the to what when where which who why will with you".split())


class NomicEmbeddings(OllamaEmbeddings):
    """Ingestion used 'search_document: ', so questions need 'search_query: '."""

    def embed_query(self, text):
        return super().embed_query(f"search_query: {text}")


def client():
    return chromadb.HttpClient(host=config.CHROMA_HOST, port=config.CHROMA_PORT)


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()) if w not in STOPWORDS]


def _where(source):
    return {"source": source} if source else None


def vector_search(question, source=None):
    store = Chroma(
        client=client(), collection_name=config.COLLECTION,
        embedding_function=NomicEmbeddings(model=config.EMBED_MODEL, base_url=config.OLLAMA_HOST),
        create_collection_if_not_exists=False,  # retrieval never writes
    )
    hits = store.similarity_search_with_score(question, k=config.FETCH_K, filter=_where(source))
    return [Document(id=d.id, page_content=d.page_content,
                     metadata={**d.metadata, "id": d.id, "distance": round(score, 3)})
            for d, score in hits]


def keyword_search(question, source=None):
    # Read fresh every time, so newly ingested files are searchable at once.
    got = client().get_collection(config.COLLECTION, embedding_function=None).get(
        where=_where(source), include=["documents", "metadatas"])
    words = set(tokens(question))
    if not got["ids"] or not words:
        return []
    corpus = [tokens(d) or ["-"] for d in got["documents"]]
    scores = BM25Plus(corpus).get_scores(list(words))
    ranked = sorted((i for i in range(len(corpus)) if words & set(corpus[i])),
                    key=lambda i: scores[i], reverse=True)[:config.FETCH_K]
    return [Document(id=got["ids"][i], page_content=got["documents"][i],
                     metadata={**got["metadatas"][i], "id": got["ids"][i]})
            for i in ranked]


def find(question, source=None, top_k=config.TOP_K):
    by_meaning = vector_search(question, source)
    by_words = keyword_search(question, source)
    fusion = EnsembleRetriever(
        retrievers=[RunnableLambda(vector_search), RunnableLambda(keyword_search)],
        weights=[config.VECTOR_WEIGHT, config.KEYWORD_WEIGHT], id_key="id")
    merged = fusion.weighted_reciprocal_rank([by_meaning, by_words])[:top_k]

    meaning_rank = {d.id: n for n, d in enumerate(by_meaning, 1)}
    word_rank = {d.id: n for n, d in enumerate(by_words, 1)}
    for doc in merged:
        doc.metadata["meaning_rank"] = meaning_rank.get(doc.id)
        doc.metadata["keyword_rank"] = word_rank.get(doc.id)
    return merged
