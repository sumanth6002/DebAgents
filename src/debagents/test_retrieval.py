import chromadb
import numpy as np
from chromadb.config import Settings

from debagents import retrieval


def fixture_embedding(texts):
    return [np.array([1.0, 0.0]) if "aircraft" in text or "airliner" in text else np.array([0.0, 1.0]) for text in texts]


def test_semantic_ranking_and_persistent_session_isolation(tmp_path, monkeypatch):
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"), settings=Settings(anonymized_telemetry=False))
    config = {"hnsw": {"space": "cosine"}}
    collection = client.get_or_create_collection("test_evidence", configuration=config, embedding_function=None)
    monkeypatch.setattr(retrieval, "evidence_collection", lambda: collection)
    monkeypatch.setattr(retrieval, "embed_documents", fixture_embedding)
    monkeypatch.setattr(retrieval, "embed_query", lambda query: fixture_embedding([query])[0])
    sources = [
        {"url": "https://airbus.com/a320", "title": "Specification", "content": "The aircraft is thirty-seven metres long."},
        {"url": "https://www.gov.uk/garden", "title": "Gardening", "content": "Plants need water."},
    ]
    private = [{"url": "https://another.test", "title": "Private", "content": "An airliner stored in a different session."}]
    ours = retrieval.chunk_sources("session-a", sources)
    theirs = retrieval.chunk_sources("session-b", private)
    retrieval.vector_scores("session-b", theirs, ["airliner"], 2)
    distances, = retrieval.vector_scores("session-a", ours, ["airliner"], 2)
    assert distances.keys() == ours.keys()
    assert retrieval.rank(ours, "airliner", distances, 1)[0]["url"] == sources[0]["url"]
    collection = client.get_collection("test_evidence", embedding_function=None)
    retrieval.vector_scores("session-a", ours, [], 2)
    assert collection.count() == len(ours) + len(theirs)
    assert collection.get(where={"thread_id": "session-b"}, include=[])["ids"] == list(theirs)
