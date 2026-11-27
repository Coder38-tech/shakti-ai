import os
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base
from app.core.config import settings

db_url = settings.DATABASE_URL
if db_url.startswith("postgresql://"):
    db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)
elif db_url.startswith("sqlite+aiosqlite:///."):
    backend_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    rel_path = db_url.replace("sqlite+aiosqlite:///.", "")
    abs_path = os.path.join(backend_root, rel_path.lstrip("/\\"))
    db_url = f"sqlite+aiosqlite:///{abs_path}"

engine = create_async_engine(db_url, echo=settings.DEBUG)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
