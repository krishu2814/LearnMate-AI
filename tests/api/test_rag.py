import uuid

import pytest
from httpx import AsyncClient


def random_email() -> str:
    return f"rag_{uuid.uuid4().hex[:8]}@example.com"


async def get_auth_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "RAG Tester",
            "skill_level": "intermediate",
            "daily_study_minutes": 60,
        },
    )
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_hybrid_rag_ingest_query_citations_and_isolation(client: AsyncClient):
    headers_a = await get_auth_headers(client, random_email())
    headers_b = await get_auth_headers(client, random_email())

    # Ingest two distinct documents for User A
    doc1 = await client.post(
        "/api/v1/rag/documents",
        headers=headers_a,
        json={
            "title": "PostgreSQL MVCC & Indexing",
            "content": (
                "PostgreSQL uses Multi-Version Concurrency Control (MVCC) so readers never block writers "
                "and writers never block readers. B-Tree indexes support equality and range queries efficiently, "
                "while GIN indexes accelerate JSONB containment and full-text search."
            ),
            "source_type": "markdown",
        },
    )
    assert doc1.status_code == 201
    doc1_id = doc1.json()["document_id"]

    # Multipart upload
    upload_resp = await client.post(
        "/api/v1/rag/documents/upload",
        headers=headers_a,
        files={
            "file": (
                "redis_notes.md",
                b"Redis Lua scripts execute atomically on a single thread avoiding race conditions in distributed rate limiters.",
                "text/markdown",
            )
        },
        data={"title": "Redis Atomic Lua Notes"},
    )
    assert upload_resp.status_code == 201

    # Query specifically for PostgreSQL MVCC -> should rank doc1 first with citations & high faithfulness
    q_resp = await client.post(
        "/api/v1/rag/query",
        headers=headers_a,
        json={"query": "How does PostgreSQL MVCC prevent readers blocking writers?", "top_k": 2},
    )
    assert q_resp.status_code == 200
    q_data = q_resp.json()
    assert len(q_data["citations"]) >= 1
    assert q_data["citations"][0]["document_title"] == "PostgreSQL MVCC & Indexing"
    assert "[1]" in q_data["answer"]
    assert q_data["faithfulness_score"] >= 0.7

    # User B cannot see or delete User A's documents
    list_b = await client.get("/api/v1/rag/documents", headers=headers_b)
    assert list_b.status_code == 200
    assert len(list_b.json()) == 0

    del_b = await client.delete(f"/api/v1/rag/documents/{doc1_id}", headers=headers_b)
    assert del_b.status_code == 404

    del_a = await client.delete(f"/api/v1/rag/documents/{doc1_id}", headers=headers_a)
    assert del_a.status_code == 204
