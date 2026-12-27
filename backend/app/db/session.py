import os
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import QueuePool

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "sqlite+aiosqlite:///./twiggy_genie.db"

from backend.app.db.models import Base
# Create async engine with pool parameters and connect_args for Neon / SQLite stability
connect_args = {"timeout": 30}
if "sqlite" not in DATABASE_URL:
    connect_args.update({"statement_cache_size": 0, "prepared_statement_cache_size": 0})

engine = create_async_engine(
    DATABASE_URL,
    pool_size=5,
    max_overflow=5,
    pool_pre_ping=True,
    pool_recycle=300,
    connect_args=connect_args,
    echo=False
)


AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

from fastapi import FastAPI
from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure tables and demo accounts
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        try:
            from backend.app.services.auth import ensure_demo_accounts
            await ensure_demo_accounts(db)
        except Exception:
            pass
    yield
    # Shutdown: dispose engine cleanly
    await engine.dispose()


