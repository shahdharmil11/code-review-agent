import uuid

import pytest
from httpx import ASGITransport, AsyncClient

import main

pytestmark = pytest.mark.asyncio


async def test_clean_pr_is_marked_reviewed(monkeypatch):
    marked = []

    async def mark_reviewed(pr_id):
        marked.append(pr_id)

    monkeypatch.setattr(main, "mark_reviewed", mark_reviewed)
    pr_id = uuid.uuid4()
    body = {"pr_id": str(pr_id), "repo_full_name": "acme/shop", "pr_number": 7, "installation_id": 1, "findings": []}

    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        response = await client.post("/post-review", json=body)

    assert response.status_code == 200
    assert marked == [pr_id]
