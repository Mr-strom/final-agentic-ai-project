"""RAG retriever returning ranked passages with similarity scores and formatted citations."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb

from app.config import get_settings
from app.rag.ingest import get_embedder, ingest_documents


def _get_collection():
    settings = get_settings()
    persist_dir = Path(settings.chroma_persist_dir)
    client = chromadb.PersistentClient(path=str(persist_dir))
    try:
        col = client.get_collection(name=settings.chroma_collection)
        if col.count() == 0:
            ingest_documents(reset=False)
            col = client.get_collection(name=settings.chroma_collection)
        return col
    except Exception:
        ingest_documents(reset=True)
        return client.get_collection(name=settings.chroma_collection)


def retrieve_passages(query: str, top_k: int | None = None) -> dict[str, Any]:
    """Query ChromaDB and return passages with [source file, page/section] citations and confidence."""
    settings = get_settings()
    k = top_k or settings.rag_top_k
    collection = _get_collection()
    embedder = get_embedder(settings.embedding_model)
    q_emb = embedder.encode([query], normalize_embeddings=True).tolist()

    results = collection.query(
        query_embeddings=q_emb,
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    passages: list[dict[str, Any]] = []
    for doc, meta, dist in zip(docs, metas, dists):
        # Chroma cosine distance = 1 - cosine_similarity
        similarity = round(max(0.0, 1.0 - float(dist)), 4)
        citation = f"[{meta['source_file']}, {meta['location']}]"
        passages.append(
            {
                "text": doc,
                "source_file": meta["source_file"],
                "location": meta["location"],
                "doc_id": meta.get("doc_id", meta["source_file"]),
                "doc_date": meta.get("doc_date", "unknown"),
                "similarity": similarity,
                "citation": citation,
            }
        )

    max_sim = max((p["similarity"] for p in passages), default=0.0)
    sufficient_evidence = max_sim >= settings.rag_similarity_threshold and len(passages) > 0
    return {
        "query": query,
        "passages": passages,
        "max_similarity": max_sim,
        "threshold": settings.rag_similarity_threshold,
        "sufficient_evidence": sufficient_evidence,
    }


if __name__ == "__main__":
    import sys

    q = " ".join(sys.argv[1:]) or "What is the overdue fine for library books?"
    out = retrieve_passages(q)
    print(f"Query: {out['query']}")
    print(f"Max similarity: {out['max_similarity']} (threshold={out['threshold']}, sufficient={out['sufficient_evidence']})")
    for p in out["passages"][:3]:
        print(f"  - sim={p['similarity']} {p['citation']} (date={p['doc_date']}): {p['text'][:110]}...")
"""Category-scoped retrieval: do not treat unrelated high similarity as evidence."""
CATEGORY_FILES = {
    "attendance": ["attendance_policy.md", "circular_2025_03_attendance_revision.md",
                   "circular_2025_09_attendance_strict.md"],
    "examinations": ["examination_rules.pdf"],
    "fees": ["fee_circulars.docx"],
    "library": ["library_rules.md"],
}


def retrieve_for_category(query: str, category: str) -> dict:
    if category not in CATEGORY_FILES:
        return {"passages": [], "sufficient_evidence": False, "max_similarity": 0.0}
    settings = get_settings()
    collection = _get_collection()
    embedding = get_embedder().encode([query], normalize_embeddings=True).tolist()
    files = CATEGORY_FILES[category]
    results = collection.query(query_embeddings=embedding, n_results=settings.rag_top_k,
                               where={"source_file": {"$in": files}},
                               include=["documents", "metadatas", "distances"])
    passages = []
    for doc, meta, distance in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
        passages.append({"text": doc, "source_file": meta["source_file"], "location": meta["location"],
                         "doc_id": meta["doc_id"], "doc_date": meta["doc_date"],
                         "similarity": round(1 - float(distance), 4),
                         "citation": f"[{meta['source_file']}, {meta['location']}]"})
    max_similarity = max((p["similarity"] for p in passages), default=0)
    sufficient = max_similarity >= settings.rag_similarity_threshold
    relevant = [p for p in passages if p["similarity"] >= settings.rag_similarity_threshold]
    # When an eligibility circular is relevant, fetch its counterpart as well rather
    # than silently choosing the newest circular or relying on top-k rank.
    circulars = files[1:] if category == "attendance" else []
    if sufficient and any(p["source_file"] in circulars and "Section 1" in p["location"] for p in relevant):
        for source in circulars:
            rows = collection.get(where={"source_file": source}, include=["documents", "metadatas"])
            for doc, meta in zip(rows["documents"], rows["metadatas"]):
                if "Section 1" not in meta["location"] or any(p["text"] == doc for p in relevant):
                    continue
                relevant.append({"text": doc, "source_file": source, "location": meta["location"],
                                 "doc_id": meta["doc_id"], "doc_date": meta["doc_date"], "similarity": None,
                                 "citation": f"[{source}, {meta['location']}]", "retrieval": "linked circular"})
    return {"passages": relevant, "sufficient_evidence": sufficient, "max_similarity": max_similarity}
