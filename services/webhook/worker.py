import asyncio
import os
import uuid

import httpx
from celery import Celery, Task
from sqlalchemy import update
from sqlalchemy.ext.asyncio import create_async_engine

from models import PullRequest, Settings

redis_url = os.environ.get("REDIS_URL", "redis://redis:6379/0")
app = Celery("webhook", broker=redis_url, backend=redis_url)
app.conf.task_routes = {
    "analyze_pr": {"queue": "webhook"},
    "trigger_learning": {"queue": "learning"},
}


async def mark_failed(pr_id: str):
    engine = create_async_engine(Settings().database_url)
    async with engine.begin() as conn:
        await conn.execute(update(PullRequest).where(PullRequest.id == uuid.UUID(pr_id)).values(status="failed"))
    await engine.dispose()


class ReviewTask(Task):
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        asyncio.run(mark_failed(args[0]))


# After a read timeout the review may still finish, so a retry could post it twice
@app.task(
    name="analyze_pr",
    base=ReviewTask,
    autoretry_for=(httpx.HTTPError,),
    dont_autoretry_for=(httpx.ReadTimeout,),
    max_retries=3,
    retry_backoff=5,
)
def analyze_pr(pr_id: str, pr_number: int, repo_full_name: str, head_sha: str, installation_id: int):
    with httpx.Client() as client:
        response = client.post(
            "http://orchestrator:8002/analyze",
            json={
                "pr_id": pr_id,
                "pr_number": pr_number,
                "repo_full_name": repo_full_name,
                "head_sha": head_sha,
                "installation_id": installation_id,
            },
            timeout=120,
        )
        response.raise_for_status()
