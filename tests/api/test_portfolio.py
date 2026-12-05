import uuid

import pytest
from httpx import AsyncClient


def random_email() -> str:
    return f"portfolio_user_{uuid.uuid4().hex[:8]}@example.com"


async def get_auth_headers(client: AsyncClient, email: str) -> dict:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Career Builder",
            "skill_level": "advanced",
            "daily_study_minutes": 90,
        },
    )
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_evidence_preview_reflects_activity(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    # Complete a Pomodoro focus session to generate real telemetry evidence
    focus_resp = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={
            "title": "Build Portfolio Evidence",
            "topic": "Distributed Systems",
            "session_type": "deep_work",
            "target_duration_minutes": 50,
        },
    )
    session_id = focus_resp.json()["id"]
    await client.post(
        f"/api/v1/focus/sessions/{session_id}/complete",
        headers=headers,
        json={"actual_duration_minutes": 45, "focus_rating": 5, "user_notes": "Consensus"},
    )

    # Check evidence preview endpoint
    ev_resp = await client.get("/api/v1/portfolio/evidence", headers=headers)
    assert ev_resp.status_code == 200
    ev = ev_resp.json()
    assert ev["deep_work_minutes"] >= 45
    assert "Distributed Systems" in ev["top_topics"]


@pytest.mark.asyncio
async def test_generate_and_export_portfolio_showcase(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    gen_resp = await client.post(
        "/api/v1/portfolio/generate",
        headers=headers,
        json={
            "target_role": "Principal Python Architect",
            "showcase_type": "star_project",
            "focus_topic": "Async Event-Driven Pipelines",
            "custom_context": "Built production learning backend with FastAPI and MySQL 8.",
            "is_public": False,
        },
    )
    assert gen_resp.status_code == 201
    data = gen_resp.json()
    item_id = data["id"]
    assert data["target_role"] == "Principal Python Architect"
    assert data["showcase_type"] == "star_project"
    assert data["star_situation"] is not None
    assert data["star_action"] is not None
    assert data["star_result"] is not None
    assert len(data["resume_bullets"]) >= 3
    assert len(data["verified_skills"]) >= 3
    assert "deep_work_minutes" in data["evidence_snapshot"]

    # Gamification XP awarded (+20 XP)
    profile = (await client.get("/api/v1/gamification/profile", headers=headers)).json()
    assert profile["total_xp"] >= 20

    # Export clean Markdown
    export_resp = await client.get(f"/api/v1/portfolio/{item_id}/export", headers=headers)
    assert export_resp.status_code == 200
    export_data = export_resp.json()
    assert export_data["filename"].endswith(".md")
    assert "## STAR Architecture Breakdown" in export_data["markdown_content"]
    assert "## Resume Highlights" in export_data["markdown_content"]


@pytest.mark.asyncio
async def test_portfolio_crud_and_privacy_isolation(client: AsyncClient):
    owner = await get_auth_headers(client, random_email())
    other = await get_auth_headers(client, random_email())

    # Owner generates a private showcase
    item_id = (
        await client.post(
            "/api/v1/portfolio/generate",
            headers=owner,
            json={
                "target_role": "Backend Lead",
                "showcase_type": "resume_profile",
                "is_public": False,
            },
        )
    ).json()["id"]

    # List items for owner
    list_resp = await client.get("/api/v1/portfolio?showcase_type=resume_profile", headers=owner)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # Other user cannot view private item (404) or edit/delete (403)
    assert (await client.get(f"/api/v1/portfolio/{item_id}", headers=other)).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/portfolio/{item_id}",
            headers=other,
            json={"headline": "Tampered Headline"},
        )
    ).status_code == 403
    assert (await client.delete(f"/api/v1/portfolio/{item_id}", headers=other)).status_code == 403

    # Owner toggles item to public -> other user can view & export, still cannot edit
    patch_resp = await client.patch(
        f"/api/v1/portfolio/{item_id}",
        headers=owner,
        json={"headline": "Updated Principal Headline", "is_public": True},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_public"] is True

    other_get = await client.get(f"/api/v1/portfolio/{item_id}", headers=other)
    assert other_get.status_code == 200
    assert other_get.json()["headline"] == "Updated Principal Headline"

    # Owner deletes showcase
    del_resp = await client.delete(f"/api/v1/portfolio/{item_id}", headers=owner)
    assert del_resp.status_code == 204
    assert (await client.get(f"/api/v1/portfolio/{item_id}", headers=owner)).status_code == 404


@pytest.mark.asyncio
async def test_unauthenticated_portfolio_rejected(client: AsyncClient):
    assert (await client.get("/api/v1/portfolio/evidence")).status_code == 401
    assert (
        await client.post(
            "/api/v1/portfolio/generate",
            json={"target_role": "Developer"},
        )
    ).status_code == 401
