from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DocumentIngestRequest(BaseModel):
    """Payload for ingesting custom study notes or reference docs into Hybrid RAG."""

    title: str = Field(..., min_length=2, max_length=200)
    content: str = Field(..., min_length=20, max_length=200_000)
    source_type: Literal["markdown", "notes", "transcript"] = "markdown"
    chunk_size: int = Field(default=600, ge=150, le=2000)
    chunk_overlap: int = Field(default=100, ge=0, le=500)


class DocumentIngestResponse(BaseModel):
    document_id: str
    title: str
    source_type: str
    chunk_count: int
    created_at: datetime


class DocumentSummaryResponse(BaseModel):
    document_id: str
    title: str
    source_type: str
    chunk_count: int
    created_at: datetime


class RAGChunkCitation(BaseModel):
    citation_index: int
    chunk_id: str
    document_id: str
    document_title: str
    chunk_index: int
    excerpt: str
    bm25_score: float
    vector_score: float
    rrf_score: float


class RAGQueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=10)


class RAGQueryResponse(BaseModel):
    query: str
    answer: str
    faithfulness_score: float = Field(..., ge=0.0, le=1.0)
    citations: list[RAGChunkCitation] = Field(default_factory=list)
