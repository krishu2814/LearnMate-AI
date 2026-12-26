from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.core.exceptions import BadRequestException
from app.core.rate_limit import rate_limit
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.rag import (
    DocumentIngestRequest,
    DocumentIngestResponse,
    DocumentSummaryResponse,
    RAGQueryRequest,
    RAGQueryResponse,
)
from app.services.rag_service import HybridRAGService

router = APIRouter(prefix="/rag", tags=["Hybrid RAG Study Knowledge Base"])


@router.post(
    "/documents",
    response_model=DocumentIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest study notes or Markdown text into Hybrid RAG index",
)
async def ingest_document(
    payload: DocumentIngestRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> DocumentIngestResponse:
    service = HybridRAGService()
    return await service.ingest_document(user_id=current_user.id, payload=payload)


@router.post(
    "/documents/upload",
    response_model=DocumentIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a Markdown or text study document into Hybrid RAG",
)
async def upload_document(
    file: Annotated[UploadFile, File(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    title: Annotated[str | None, Form()] = None,
) -> DocumentIngestResponse:
    raw = await file.read()
    if len(raw) > 1_000_000:
        raise BadRequestException("File exceeds 1 MB limit")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BadRequestException("Only UTF-8 text/Markdown files are supported") from exc

    doc_title = (title or file.filename or "Uploaded Study Note").strip()
    if len(text.strip()) < 20:
        raise BadRequestException("Document content must be at least 20 characters")

    service = HybridRAGService()
    return await service.ingest_document(
        user_id=current_user.id,
        payload=DocumentIngestRequest(title=doc_title, content=text, source_type="markdown"),
    )


@router.get(
    "/documents",
    response_model=list[DocumentSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List learner's indexed Hybrid RAG documents",
)
async def list_documents(
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[DocumentSummaryResponse]:
    service = HybridRAGService()
    return await service.list_documents(user_id=current_user.id)


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an indexed document from Hybrid RAG",
)
async def delete_document(
    document_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    service = HybridRAGService()
    await service.delete_document(user_id=current_user.id, document_id=document_id)


@router.post(
    "/query",
    response_model=RAGQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Query indexed study materials via Hybrid BM25 + Vector RRF with inline citations",
    dependencies=[Depends(rate_limit("ai"))],
)
async def query_documents(
    payload: RAGQueryRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> RAGQueryResponse:
    service = HybridRAGService()
    return await service.query_documents(
        user_id=current_user.id,
        query=payload.query,
        top_k=payload.top_k,
    )
