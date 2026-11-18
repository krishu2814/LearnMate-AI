import uuid

import pytest
from httpx import AsyncClient


def random_email() -> str:
    return f"note_student_{uuid.uuid4().hex[:8]}@example.com"


async def get_auth_headers(client: AsyncClient, email: str, password: str = "Password123!") -> dict:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Note Scholar",
            "skill_level": "intermediate",
            "daily_study_minutes": 60,
        },
    )
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_synthesize_ai_study_note(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    resp = await client.post(
        "/api/v1/notes/synthesize",
        headers=headers,
        json={
            "topic": "Redis In-Memory Caching",
            "format_type": "cheat_sheet",
            "custom_instructions": "Include TTL expiry and cache invalidation strategies",
        },
    )

    assert resp.status_code == 201
    data = resp.json()
    assert "Redis In-Memory Caching" in data["title"]
    assert len(data["content"]) > 0
    assert len(data["cheat_sheet"]) > 0
    assert data["is_ai_generated"] is True
    assert data["is_pinned"] is False
    assert len(data["tags"]) >= 1


@pytest.mark.asyncio
async def test_synthesize_ai_study_note_grounded_in_lesson(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    courses = (await client.get("/api/v1/courses")).json()
    course_id = courses[0]["id"]
    course_detail = (await client.get(f"/api/v1/courses/{course_id}")).json()
    lesson_id = course_detail["modules"][0]["lessons"][0]["id"]

    resp = await client.post(
        "/api/v1/notes/synthesize",
        headers=headers,
        json={
            "topic": "Curriculum Async Synthesis",
            "format_type": "quick_summary",
            "lesson_id": lesson_id,
        },
    )

    assert resp.status_code == 201
    data = resp.json()
    assert data["lesson_id"] == lesson_id
    assert data["is_ai_generated"] is True


@pytest.mark.asyncio
async def test_synthesize_ai_study_note_invalid_lesson(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    resp = await client.post(
        "/api/v1/notes/synthesize",
        headers=headers,
        json={
            "topic": "Invalid Lesson Test",
            "format_type": "cheat_sheet",
            "lesson_id": "nonexistent-lesson-id-999",
        },
    )

    assert resp.status_code == 404
    assert "not found" in resp.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_manual_note_crud_lifecycle(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    # 1. Create note
    create_payload = {
        "title": "PostgreSQL Isolation Levels",
        "content": "Read uncommitted, Read committed, Repeatable read, Serializable.",
        "cheat_sheet": "| Level | Dirty Read | Non-repeatable | Phantom |\n| --- | --- | --- | --- |",
        "tags": ["sql", "databases", "acid"],
        "is_pinned": False,
    }
    create_resp = await client.post("/api/v1/notes", headers=headers, json=create_payload)
    assert create_resp.status_code == 201
    note_data = create_resp.json()
    note_id = note_data["id"]
    assert note_data["title"] == "PostgreSQL Isolation Levels"
    assert note_data["is_ai_generated"] is False

    # 2. Get note by ID
    get_resp = await client.get(f"/api/v1/notes/{note_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == note_id

    # 3. Update note (pin it and update title)
    update_resp = await client.patch(
        f"/api/v1/notes/{note_id}",
        headers=headers,
        json={"title": "Updated ACID Isolation Levels", "is_pinned": True},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["title"] == "Updated ACID Isolation Levels"
    assert update_resp.json()["is_pinned"] is True

    # 4. Delete note
    del_resp = await client.delete(f"/api/v1/notes/{note_id}", headers=headers)
    assert del_resp.status_code == 204

    # 5. Verify 404 after deletion
    verify_resp = await client.get(f"/api/v1/notes/{note_id}", headers=headers)
    assert verify_resp.status_code == 404


@pytest.mark.asyncio
async def test_list_notes_with_search_and_tag_filter(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    # Create note 1
    await client.post(
        "/api/v1/notes",
        headers=headers,
        json={
            "title": "FastAPI Dependency Injection",
            "content": "Depends yields scoped session.",
            "tags": ["fastapi", "python"],
        },
    )
    # Create note 2
    await client.post(
        "/api/v1/notes",
        headers=headers,
        json={
            "title": "Docker Compose Networking",
            "content": "Bridge networks and DNS discovery.",
            "tags": ["devops", "docker"],
        },
    )

    # List all
    all_resp = await client.get("/api/v1/notes", headers=headers)
    assert all_resp.status_code == 200
    assert len(all_resp.json()) == 2

    # Filter by tag
    tag_resp = await client.get("/api/v1/notes?tag=docker", headers=headers)
    assert tag_resp.status_code == 200
    tag_notes = tag_resp.json()
    assert len(tag_notes) == 1
    assert tag_notes[0]["title"] == "Docker Compose Networking"

    # Search keyword
    search_resp = await client.get("/api/v1/notes?search=Dependency", headers=headers)
    assert search_resp.status_code == 200
    search_notes = search_resp.json()
    assert len(search_notes) == 1
    assert "Dependency" in search_notes[0]["title"]


@pytest.mark.asyncio
async def test_export_note_markdown(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    create_resp = await client.post(
        "/api/v1/notes",
        headers=headers,
        json={
            "title": "Exportable Revision Note",
            "content": "## Core Thesis\nComprehensive markdown for offline review.",
            "cheat_sheet": "- Fact 1\n- Fact 2",
            "tags": ["revision", "cheatsheet"],
        },
    )
    note_id = create_resp.json()["id"]

    export_resp = await client.get(f"/api/v1/notes/{note_id}/export", headers=headers)
    assert export_resp.status_code == 200
    export_data = export_resp.json()
    assert export_data["id"] == note_id
    assert "# Exportable Revision Note" in export_data["markdown_content"]
    assert "## Quick-Reference Cheat Sheet" in export_data["markdown_content"]
    assert "Fact 1" in export_data["markdown_content"]


@pytest.mark.asyncio
async def test_notes_row_level_isolation(client: AsyncClient):
    headers_a = await get_auth_headers(client, random_email())
    headers_b = await get_auth_headers(client, random_email())

    # User A creates a note
    create_resp = await client.post(
        "/api/v1/notes",
        headers=headers_a,
        json={"title": "Private Note A", "content": "Top secret revision notes"},
    )
    note_id = create_resp.json()["id"]

    # User B cannot access User A's note -> 404
    get_b = await client.get(f"/api/v1/notes/{note_id}", headers=headers_b)
    assert get_b.status_code == 404

    # User B cannot update User A's note -> 404
    patch_b = await client.patch(
        f"/api/v1/notes/{note_id}",
        headers=headers_b,
        json={"title": "Malicious Tamper"},
    )
    assert patch_b.status_code == 404

    # User B cannot delete User A's note -> 404
    del_b = await client.delete(f"/api/v1/notes/{note_id}", headers=headers_b)
    assert del_b.status_code == 404


@pytest.mark.asyncio
async def test_unauthenticated_note_endpoints(client: AsyncClient):
    fake_id = str(uuid.uuid4())

    res_syn = await client.post("/api/v1/notes/synthesize", json={"topic": "Test"})
    assert res_syn.status_code == 401

    res_create = await client.post("/api/v1/notes", json={"title": "T", "content": "Content"})
    assert res_create.status_code == 401

    res_list = await client.get("/api/v1/notes")
    assert res_list.status_code == 401

    res_get = await client.get(f"/api/v1/notes/{fake_id}")
    assert res_get.status_code == 401

    res_patch = await client.patch(f"/api/v1/notes/{fake_id}", json={"title": "U"})
    assert res_patch.status_code == 401

    res_del = await client.delete(f"/api/v1/notes/{fake_id}")
    assert res_del.status_code == 401

    res_export = await client.get(f"/api/v1/notes/{fake_id}/export")
    assert res_export.status_code == 401
