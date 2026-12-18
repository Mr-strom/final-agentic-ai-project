"""Document ingestion: parses PDF, DOCX, and MD files with page/section metadata into ChromaDB."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from docx import Document
from pypdf import PdfReader

from app.config import get_settings


def _extract_doc_metadata(text: str, filename: str) -> dict[str, str]:
    """Pull circular number and issue/effective date from document header if present."""
    circ_match = re.search(r"Circular No\.?:\s*([A-Z0-9/\-]+)", text, re.IGNORECASE)
    doc_match = re.search(r"Document ID:\s*([A-Z0-9/\-]+)", text, re.IGNORECASE)
    date_match = re.search(r"(?:Issue|Effective)\s+Date:\s*(\d{4}-\d{2}-\d{2})", text, re.IGNORECASE)
    return {
        "source_file": filename,
        "doc_id": (circ_match.group(1) if circ_match else (doc_match.group(1) if doc_match else filename)),
        "doc_date": date_match.group(1) if date_match else "unknown",
    }


def _chunk_text(text: str, max_chars: int = 900, overlap: int = 120) -> list[str]:
    """Split text into paragraph-aware overlapping chunks."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 <= max_chars:
            current = f"{current}\n\n{para}".strip()
        else:
            if current:
                chunks.append(current)
            if len(para) <= max_chars:
                tail = current[-overlap:] if overlap and current else ""
                current = f"{tail}\n{para}".strip() if tail else para
            else:
                for i in range(0, len(para), max_chars - overlap):
                    chunks.append(para[i : i + max_chars].strip())
                current = ""
    if current:
        chunks.append(current)
    return chunks


def _parse_markdown(path: Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8")
    meta = _extract_doc_metadata(raw, path.name)
    sections = re.split(r"(?=^##\s+)", raw, flags=re.MULTILINE)
    records: list[dict[str, Any]] = []
    for idx, sec in enumerate(sections, start=1):
        sec = sec.strip()
        if not sec:
            continue
        heading_match = re.match(r"^##?\s+(.+)", sec)
        section_label = heading_match.group(1).strip() if heading_match else f"Part {idx}"
        for chunk in _chunk_text(sec):
            records.append(
                {
                    "text": chunk,
                    "metadata": {**meta, "location": section_label, "file_type": "md"},
                }
            )
    return records


def _parse_pdf(path: Path) -> list[dict[str, Any]]:
    reader = PdfReader(str(path))
    full_head = reader.pages[0].extract_text() or "" if reader.pages else ""
    meta = _extract_doc_metadata(full_head, path.name)
    records: list[dict[str, Any]] = []
    for page_num, page in enumerate(reader.pages, start=1):
        page_text = (page.extract_text() or "").strip()
        if not page_text:
            continue
        sec_match = re.search(r"(Section\s+\d+[^\n]*)", page_text)
        sec_hint = f"Page {page_num} ({sec_match.group(1).strip()})" if sec_match else f"Page {page_num}"
        for chunk in _chunk_text(page_text):
            records.append(
                {
                    "text": chunk,
                    "metadata": {**meta, "location": sec_hint, "file_type": "pdf"},
                }
            )
    return records


def _parse_docx(path: Path) -> list[dict[str, Any]]:
    doc = Document(str(path))
    all_lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    meta = _extract_doc_metadata("\n".join(all_lines[:5]), path.name)
    records: list[dict[str, Any]] = []
    current_section = "Overview"
    buffer: list[str] = []

    def flush() -> None:
        if not buffer:
            return
        body = "\n\n".join(buffer)
        for chunk in _chunk_text(body):
            records.append(
                {
                    "text": chunk,
                    "metadata": {**meta, "location": current_section, "file_type": "docx"},
                }
            )
        buffer.clear()

    for p in doc.paragraphs:
        txt = p.text.strip()
        if not txt:
            continue
        style_name = (p.style.name or "").lower() if p.style else ""
        if "heading" in style_name or re.match(r"^Section\s+\d+:", txt):
            flush()
            current_section = txt
            buffer.append(txt)
        else:
            buffer.append(txt)
    flush()
    return records


def load_documents(docs_dir: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in sorted(docs_dir.iterdir()):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix == ".md":
            records.extend(_parse_markdown(path))
        elif suffix == ".pdf":
            records.extend(_parse_pdf(path))
        elif suffix == ".docx":
            records.extend(_parse_docx(path))
    return records


_embedder_cache: dict[str, Any] = {}


def get_embedder(model_name: str | None = None):
    from sentence_transformers import SentenceTransformer
    name = model_name or get_settings().embedding_model
    if name not in _embedder_cache:
        _embedder_cache[name] = SentenceTransformer(name)
    return _embedder_cache[name]


def ingest_documents(reset: bool = True) -> dict[str, Any]:
    """Ingest all sample documents into ChromaDB with cosine distance space."""
    import chromadb
    settings = get_settings()
    docs_dir = Path(settings.sample_docs_dir)
    records = load_documents(docs_dir)
    if not records:
        raise RuntimeError(f"No documents found in {docs_dir}")

    persist_dir = Path(settings.chroma_persist_dir)
    persist_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(persist_dir))

    if reset:
        try:
            client.delete_collection(settings.chroma_collection)
        except Exception:
            pass

    collection = client.get_or_create_collection(
        name=settings.chroma_collection,
        metadata={"hnsw:space": "cosine"},
    )

    embedder = get_embedder(settings.embedding_model)
    texts = [r["text"] for r in records]
    embeddings = embedder.encode(texts, normalize_embeddings=True).tolist()
    ids = [f"chunk-{i:04d}" for i in range(len(records))]
    metadatas = [r["metadata"] for r in records]

    collection.upsert(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)

    files = sorted({r["metadata"]["source_file"] for r in records})
    return {"files_ingested": files, "chunks_indexed": len(records), "persist_dir": str(persist_dir)}


if __name__ == "__main__":
    summary = ingest_documents(reset=True)
    print("Ingestion complete:", summary)

