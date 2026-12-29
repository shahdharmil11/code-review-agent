from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from models import Settings

settings = Settings()
engine = create_async_engine(settings.database_url)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

app = FastAPI()


@app.get("/health")
async def health():
    return {"status": "ok"}


def _finding_summary_line(f: dict) -> str:
    severity = f.get("severity", "info").upper()
    return f"**[{severity}]** `{f.get('file', 'unknown')}:{f.get('line', '?')}` ({f.get('agent', '')})\n{f.get('message', '')}\n"


def _build_summary(findings: list) -> str:
    lines = ["## AI Code Review\n"] + [_finding_summary_line(f) for f in findings]
    return "\n".join(lines)
