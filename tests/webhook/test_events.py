from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import main
from models import Base, PullRequest

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def db(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(main, "AsyncSessionLocal", factory)
    yield factory
    await engine.dispose()


@pytest.fixture
def queued(monkeypatch):
    sent = []
    monkeypatch.setattr(main.analyze_pr, "apply_async", lambda args, queue: sent.append((queue, args)))
    monkeypatch.setattr(main.celery_app, "send_task", lambda name, args, queue: sent.append((queue, args)))
    return sent


async def send(action, sha="aaa", merged=False):
    body = {
        "action": action,
        "installation": {"id": 1},
        "repository": {"full_name": "acme/shop"},
        "pull_request": {"number": 7, "head": {"sha": sha}, "merged": merged},
    }
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        return await client.post("/events", json=body)


async def add_pr(db, sha, minutes_ago=0, status="reviewed"):
    async with db() as session:
        pr = PullRequest(
            repo_full_name="acme/shop",
            pr_number=7,
            head_sha=sha,
            installation_id=1,
            status=status,
            created_at=datetime.now(timezone.utc) - timedelta(minutes=minutes_ago),
        )
        session.add(pr)
        await session.commit()
        return str(pr.id)


async def test_merge_learns_from_the_latest_commit(db, queued):
    await add_pr(db, "old", minutes_ago=10)
    latest = await add_pr(db, "new")

    response = await send("closed", sha="new", merged=True)

    assert response.status_code == 202
    assert queued == [("learning", ["acme/shop", latest])]


async def test_same_commit_is_skipped_while_it_is_handled(db, queued):
    await add_pr(db, "aaa", status="pending")

    response = await send("opened", sha="aaa")

    assert response.json() == {"status": "already_processing"}
    assert queued == []


async def test_failed_commit_can_be_sent_again(db, queued):
    pr_id = await add_pr(db, "aaa", status="failed")

    response = await send("opened", sha="aaa")

    assert response.json() == {"status": "accepted"}
    assert queued == [("webhook", [pr_id, 7, "acme/shop", "aaa", 1])]
    async with db() as session:
        rows = (await session.execute(select(PullRequest))).scalars().all()
    assert [row.status for row in rows] == ["pending"]
