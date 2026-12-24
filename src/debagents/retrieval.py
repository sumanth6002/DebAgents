import asyncio
import logging
import os
import re
from functools import lru_cache
from hashlib import sha256
from threading import Lock
from time import monotonic

from debagents.evidence import canonical_url, merge_sources, retrieved_texts
from debagents.runtime import emit, track
from debagents.storage import DATA_DIR

logger = logging.getLogger(__name__)
index_lock = Lock()
retry_after = 0.0
STOP_WORDS = set("a an and are as at be been by can for from has have how in is it of on or that the their this to was were what which will with".split())


def terms(value):
    return set(re.findall(r"[^\W_]+", value.casefold())) - STOP_WORDS


def chunk_sources(thread_id, sources):
    chunks = {}
    for source in merge_sources(sources):
        for text in retrieved_texts(source):
            words = list(re.finditer(r"\S+", text[:100_000]))
            for start in range(0, len(words), 95):
                end = min(start + 120, len(words))
                excerpt = text[words[start].start():words[end - 1].end()]
                key = sha256(f"{thread_id}\n{canonical_url(source['url'])}\n{excerpt}".encode()).hexdigest()
                chunks[key] = {
                    "text": excerpt, "url": source["url"], "title": str(source.get("title") or ""),
                    "category": source["category"], "quality_signal": source["quality_signal"],
                }
                if end == len(words):
                    break
    return chunks


@lru_cache(maxsize=1)
def evidence_collection():
    import chromadb
    from chromadb.config import Settings

    path = os.getenv("DEBAGENTS_CHROMA_PATH") or str(DATA_DIR / "chroma")
    client = chromadb.PersistentClient(path=path, settings=Settings(anonymized_telemetry=False))
    return client.get_or_create_collection(name="debagents_minilm_v1",
                                           configuration={"hnsw": {"space": "cosine"}},
                                           embedding_function=None)


@lru_cache(maxsize=1)
def embedding_model():
    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

    return ONNXMiniLM_L6_V2(preferred_providers=["CPUExecutionProvider"])


def embed_documents(documents):
    return embedding_model()(documents)


@lru_cache(maxsize=256)
def embed_query(query):
    return embed_documents([query])[0]


def vector_scores(thread_id, chunks, queries, limit):
    collection = evidence_collection()
    with index_lock:
        ids = list(chunks)
        for offset in range(0, len(ids), 128):
            batch = ids[offset:offset + 128]
            existing = set(collection.get(ids=batch, include=[])["ids"])
            missing = [key for key in batch if key not in existing]
            if missing:
                documents = [chunks[key]["text"] for key in missing]
                collection.add(
                    ids=missing,
                    documents=documents,
                    embeddings=embed_documents(documents),
                    metadatas=[{k: v for k, v in chunks[key].items() if k != "text"} | {"thread_id": thread_id} for key in missing],
                )
    if not queries:
        return []
    result = collection.query(
        query_embeddings=[embed_query(query) for query in queries],
        where={"thread_id": thread_id}, n_results=min(len(chunks), max(limit * 5, 16)),
        include=["distances"],
    )
    return [dict(zip(ids, distances, strict=True)) for ids, distances in zip(result["ids"], result["distances"], strict=True)]


def rank(chunks, query, distances, limit):
    query_terms = terms(query)
    scores = []
    for key, chunk in chunks.items():
        hit = terms(chunk["title"] + " " + chunk["text"]) & query_terms
        lexical = len(hit) / max(1, len(query_terms))
        semantic = max(0.0, 1.0 - distances[key]) if key in distances else 0.0
        score = (.74 * semantic + .18 * lexical if distances else .92 * lexical) + .08 * chunk["quality_signal"]
        scores.append((score, key, chunk))
    selected = []
    urls = {}
    seen_text = set()
    for _, _, chunk in sorted(scores, reverse=True):
        url = canonical_url(chunk["url"])
        text = chunk["text"]
        if urls.get(url, 0) > 1 or text in seen_text:
            continue
        urls[url] = urls.get(url, 0) + 1
        seen_text.add(text)
        selected.append({**chunk, "title": chunk["title"][:240]})
        if len(selected) == limit:
            break
    return selected


async def retrieve(thread_id, sources, queries, limit=5):
    global retry_after
    chunks = await asyncio.to_thread(chunk_sources, thread_id, sources)
    if not chunks:
        return [[] for _ in queries]
    distances = []
    if thread_id and os.getenv("DEBAGENTS_RAG", "on") != "off" and monotonic() >= retry_after:
        try:
            async with asyncio.timeout(12):
                distances = await asyncio.to_thread(vector_scores, thread_id, chunks, queries, limit)
            if queries:
                track("vector_queries", len(queries))
                emit("activity", phase="retrieval", message="Ranking evidence from the session index")
        except Exception as error:
            retry_after = monotonic() + (15 if isinstance(error, TimeoutError) else 120)
            logger.warning("Chroma unavailable during evidence retrieval (%s). Using lexical retrieval.", type(error).__name__)
            emit("activity", phase="retrieval", message="Using keyword and source-quality retrieval")
    return [rank(chunks, query, distances[index] if distances else {}, limit) for index, query in enumerate(queries)]


def thread_key(config):
    return str(config.get("configurable", {}).get("thread_id", ""))
