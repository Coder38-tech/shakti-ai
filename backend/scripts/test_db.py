import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from app.repositories.cyclone import cyclone
from app.core.config import settings

engine = create_async_engine(settings.DATABASE_URL)

async def main():
    async with AsyncSession(engine) as session:
        try:
            res = await cyclone.get_multi(session, skip=0, limit=10)
            print("Cyclones fetched:", len(res))
        except Exception as e:
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
