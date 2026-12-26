import json
import math
import re
import uuid
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from app.ai.providers.gemini import GeminiProvider
from app.core.ai_telemetry import compute_semantic_embedding, cosine_similarity
from app.core.exceptions import NotFoundException
from app.db.redis import get_redis_client
from app.schemas.rag import (
    DocumentIngestRequest,
    DocumentIngestResponse,
    DocumentSummaryResponse,
    RAGChunkCitation,
    RAGQueryResponse,
)

_MEMORY_RAG_STORE: dict[str, list[dict[str, Any]]] = {}


def chunk_text(text: str, chunk_size: int = 600, overlap: int = 100) -> list[str]:
    """Split text into overlapping chunks preserving word boundaries."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    step_overlap = min(overlap, chunk_size // 2)
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        if end < len(cleaned):
            space_idx = cleaned.rfind(" ", start + chunk_size // 2, end)
            if space_idx > start:
                end = space_idx
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(cleaned):
            break
        start = max(end - step_overlap, start + 1)
    return chunks


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1]


def compute_bm25_scores(query: str, corpus_texts: list[str]) -> list[float]:
    """Compute Okapi BM25 relevance scores across document chunks."""
    if not corpus_texts:
        return []
    query_terms = _tokenize(query)
    if not query_terms:
        return [0.0] * len(corpus_texts)

    docs_tokens = [_tokenize(doc) for doc in corpus_texts]
    doc_count = len(docs_tokens)
    avgdl = sum(len(d) for d in docs_tokens) / max(1, doc_count)
    k1 = 1.5
    b = 0.75

    df: Counter[str] = Counter()
    for d in docs_tokens:
        for term in set(d):
            df[term] += 1

    scores: list[float] = []
    for doc_tokens in docs_tokens:
        tf = Counter(doc_tokens)
        dl = len(doc_tokens)
        score = 0.0
        for q_term in query_terms:
            freq = tf.get(q_term, 0)
            if freq == 0:
                continue
            doc_freq = df.get(q_term, 0)
            idf = math.log(1.0 + (doc_count - doc_freq + 0.5) / (doc_freq + 0.5))
            denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
            score += idf * ((freq * (k1 + 1.0)) / max(1e-9, denom))
        scores.append(round(score, 4))
    return scores


def compute_faithfulness(answer: str, cited_excerpts: list[str]) -> float:
    """Measure lexical grounding of answer claims against cited source chunks."""
    answer_terms = set(_tokenize(answer))
    if not answer_terms or not cited_excerpts:
        return 0.0
    source_terms: set[str] = set()
    for ex in cited_excerpts:
        source_terms.update(_tokenize(ex))
    overlap = len(answer_terms & source_terms)
    return round(min(1.0, overlap / max(1, len(answer_terms))), 3)


class HybridRAGService:
    """Per-user document ingestion and Hybrid BM25 + Vector Reciprocal Rank Fusion retrieval."""

    def __init__(self, ai_provider: GeminiProvider | None = None):
        self.ai_provider = ai_provider or GeminiProvider()

    @staticmethod
    def _redis_key(user_id: str) -> str:
        return f"learnmate:rag:docs:{user_id}"

    async def _load_docs(self, user_id: str) -> list[dict[str, Any]]:
        try:
            client = get_redis_client()
            raw = await client.get(self._redis_key(user_id))
            if raw:
                return list(json.loads(raw))
        except Exception:  # noqa: BLE001
            pass
        return list(_MEMORY_RAG_STORE.get(user_id, []))

    async def _save_docs(self, user_id: str, docs: list[dict[str, Any]]) -> None:
        _MEMORY_RAG_STORE[user_id] = docs
        try:
            client = get_redis_client()
            await client.set(self._redis_key(user_id), json.dumps(docs), ex=604800)
        except Exception:  # noqa: BLE001
            pass

    async def ingest_document(
        self,
        user_id: str,
        payload: DocumentIngestRequest,
    ) -> DocumentIngestResponse:
        docs = await self._load_docs(user_id)
        doc_id = str(uuid.uuid4())
        created_at = datetime.now(UTC)
        pieces = chunk_text(
            payload.content,
            chunk_size=payload.chunk_size,
            overlap=payload.chunk_overlap,
        )
        chunks = [
            {
                "chunk_id": f"{doc_id}:{idx}",
                "document_id": doc_id,
                "document_title": payload.title,
                "chunk_index": idx,
                "text": piece,
                "vector": compute_semantic_embedding(piece),
            }
            for idx, piece in enumerate(pieces)
        ]
        record = {
            "document_id": doc_id,
            "title": payload.title,
            "source_type": payload.source_type,
            "chunk_count": len(chunks),
            "created_at": created_at.isoformat(),
            "chunks": chunks,
        }
        docs.append(record)
        await self._save_docs(user_id, docs)

        return DocumentIngestResponse(
            document_id=doc_id,
            title=payload.title,
            source_type=payload.source_type,
            chunk_count=len(chunks),
            created_at=created_at,
        )

    async def list_documents(self, user_id: str) -> list[DocumentSummaryResponse]:
        docs = await self._load_docs(user_id)
        return [
            DocumentSummaryResponse(
                document_id=str(d["document_id"]),
                title=str(d["title"]),
                source_type=str(d["source_type"]),
                chunk_count=int(d["chunk_count"]),
                created_at=datetime.fromisoformat(str(d["created_at"])),
            )
            for d in reversed(docs)
        ]

    async def delete_document(self, user_id: str, document_id: str) -> None:
        docs = await self._load_docs(user_id)
        filtered = [d for d in docs if d["document_id"] != document_id]
        if len(filtered) == len(docs):
            raise NotFoundException(f"Document '{document_id}' not found")
        await self._save_docs(user_id, filtered)

    async def query_documents(
        self,
        user_id: str,
        query: str,
        top_k: int = 4,
    ) -> RAGQueryResponse:
        docs = await self._load_docs(user_id)
        all_chunks: list[dict[str, Any]] = []
        for doc in docs:
            all_chunks.extend(doc.get("chunks", []))

        if not all_chunks:
            return RAGQueryResponse(
                query=query,
                answer="No study documents indexed yet. Upload Markdown notes or study guides to enable grounded answers with citations.",
                faithfulness_score=1.0,
                citations=[],
            )

        texts = [str(c["text"]) for c in all_chunks]
        bm25_scores = compute_bm25_scores(query, texts)
        q_vec = compute_semantic_embedding(query)
        vec_scores = [round(cosine_similarity(q_vec, c.get("vector", [])), 4) for c in all_chunks]

        # Reciprocal Rank Fusion (k=60) over sparse BM25 + dense vector rankings
        bm25_ranks = {
            idx: rank + 1
            for rank, idx in enumerate(
                sorted(range(len(all_chunks)), key=lambda i: bm25_scores[i], reverse=True)
            )
        }
        vec_ranks = {
            idx: rank + 1
            for rank, idx in enumerate(
                sorted(range(len(all_chunks)), key=lambda i: vec_scores[i], reverse=True)
            )
        }

        rrf_k = 60.0
        scored: list[tuple[float, int]] = []
        for i in range(len(all_chunks)):
            rrf = (1.0 / (rrf_k + bm25_ranks[i])) + (1.0 / (rrf_k + vec_ranks[i]))
            scored.append((round(rrf, 6), i))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        selected = scored[:top_k]

        citations: list[RAGChunkCitation] = []
        excerpts: list[str] = []
        for cite_num, (rrf_score, idx) in enumerate(selected, start=1):
            c = all_chunks[idx]
            text_val = str(c["text"])
            excerpts.append(text_val)
            citations.append(
                RAGChunkCitation(
                    citation_index=cite_num,
                    chunk_id=str(c["chunk_id"]),
                    document_id=str(c["document_id"]),
                    document_title=str(c["document_title"]),
                    chunk_index=int(c["chunk_index"]),
                    excerpt=text_val,
                    bm25_score=bm25_scores[idx],
                    vector_score=vec_scores[idx],
                    rrf_score=rrf_score,
                )
            )

        top_context = "\n".join(
            f"[{c.citation_index}] ({c.document_title}, chunk {c.chunk_index}): {c.excerpt}"
            for c in citations
        )
        if self.ai_provider.is_configured:
            prompt = (
                "Answer the student's question strictly using the provided study sources. "
                "Cite claims inline using [1], [2], etc.\n\n"
                f"Sources:\n{top_context}\n\nQuestion: {query}"
            )
            tutor_res = await self.ai_provider.tutor_chat(prompt=prompt, user_message=query)
            answer = tutor_res.reply
        else:
            lead = citations[0]
            answer = f"Based on {lead.document_title} [{lead.citation_index}]: {lead.excerpt}" + (
                f" Additional context in [{citations[1].citation_index}]: {citations[1].excerpt[:180]}"
                if len(citations) > 1
                else ""
            )

        faithfulness = compute_faithfulness(answer, excerpts)
        return RAGQueryResponse(
            query=query,
            answer=answer,
            faithfulness_score=faithfulness,
            citations=citations,
        )
