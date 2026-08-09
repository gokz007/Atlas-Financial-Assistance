"""
Document intelligence: ingest a PDF (earnings report, 10-K, deck) and answer
questions over it conversationally. Runs fully local and free:
- pdfplumber for table-aware extraction (financial tables need column alignment
  preserved — plain text extraction scrambles which number belongs to which
  quarter/column, which caused wrong-number answers)
- sentence-transformers for embeddings (no API call, no cost)
- Qdrant in local/embedded mode (no server needed)
"""
import uuid
import pdfplumber
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct

import config

_embedder = SentenceTransformer("all-MiniLM-L6-v2")  # small, fast, free, runs on CPU
_qdrant = QdrantClient(path=config.QDRANT_PATH)       # embedded local mode, no server
VECTOR_SIZE = 384  # matches all-MiniLM-L6-v2 output dim


def _collection_name(user_id: int) -> str:
    return f"user_{user_id}_docs"


def _ensure_collection(user_id: int):
    name = _collection_name(user_id)
    existing = [c.name for c in _qdrant.get_collections().collections]
    if name not in existing:
        _qdrant.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )


def _format_table(table: list) -> list:
    """
    Converts a raw table (list of rows, each a list of cells) into explicit
    'label — column: value' sentences, so each number stays tied to its
    column header even after chunking. This is the fix for wrong-number bugs
    on multi-column financial tables (e.g. Q2-2025 vs Q2-2026 side by side).
    """
    if not table or len(table) < 2:
        return []

    headers = [h.strip() if h else f"col{i}" for i, h in enumerate(table[0])]
    formatted_rows = []

    for row in table[1:]:
        if not row or not row[0]:
            continue
        row_label = (row[0] or "").strip()
        if not row_label:
            continue
        parts = []
        for i in range(1, len(row)):
            if i >= len(headers):
                continue
            value = (row[i] or "").strip()
            if value:
                parts.append(f"{headers[i]}: {value}")
        if parts:
            formatted_rows.append(f"{row_label} — " + ", ".join(parts))

    return formatted_rows


def _chunk_text(text: str, chunk_size: int = 1500, overlap: int = 300) -> list:
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap
    return [c for c in chunks if c.strip()]


def ingest_pdf(user_id: int, file_path: str, doc_label: str) -> int:
    """
    Extracts, chunks, embeds, and stores a PDF. Tables are extracted separately
    with column headers preserved per value, then chunked one-row-per-line so
    a single row is unlikely to be split across chunk boundaries.
    Returns number of chunks stored.
    """
    narrative_text_parts = []
    table_row_lines = []

    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if text.strip():
                narrative_text_parts.append(text)

            for table in page.extract_tables():
                table_row_lines.extend(_format_table(table))

    all_chunks = []

    # Narrative text (MD&A, risk factors, etc.) chunked normally
    narrative_text = "\n".join(narrative_text_parts)
    if narrative_text.strip():
        all_chunks.extend(_chunk_text(narrative_text))

    # Table rows: group a handful of rows per chunk, never splitting a row mid-way
    rows_per_chunk = 8
    for i in range(0, len(table_row_lines), rows_per_chunk):
        chunk = "\n".join(table_row_lines[i:i + rows_per_chunk])
        if chunk.strip():
            all_chunks.append(chunk)

    if not all_chunks:
        return 0

    _ensure_collection(user_id)
    vectors = _embedder.encode(all_chunks).tolist()

    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=vectors[i],
            payload={"text": all_chunks[i], "doc_label": doc_label},
        )
        for i in range(len(all_chunks))
    ]
    _qdrant.upsert(collection_name=_collection_name(user_id), points=points)
    return len(all_chunks)


def user_has_documents(user_id: int) -> bool:
    """Checks whether this user has any uploaded documents ingested, without running a search."""
    name = _collection_name(user_id)
    existing = [c.name for c in _qdrant.get_collections().collections]
    if name not in existing:
        return False
    info = _qdrant.get_collection(name)
    return info.points_count > 0


def search_documents(user_id: int, query: str, top_k: int = 6) -> list:
    """Returns the most relevant chunks for a natural-language question."""
    name = _collection_name(user_id)
    existing = [c.name for c in _qdrant.get_collections().collections]
    if name not in existing:
        return []

    query_vector = _embedder.encode([query]).tolist()[0]
    results = _qdrant.search(collection_name=name, query_vector=query_vector, limit=top_k)
    return [r.payload["text"] for r in results]

