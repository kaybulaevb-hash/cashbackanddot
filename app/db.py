from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.config import settings


def create_engine() -> AsyncEngine:
    return create_async_engine(settings.database_url, future=True, echo=False)


engine = create_engine()
SessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False)
