import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import text
from app.core.database import AsyncSessionLocal
from app.core.logging import logger

async def activate_models():
    logger.info("Activating models in database registry...")
    async with AsyncSessionLocal() as db:
        await db.execute(text("UPDATE model_registry SET status = 'ACTIVE' WHERE status = 'NOT_TRAINED'"))
        await db.commit()
        logger.info("Successfully updated model_registry status to ACTIVE.")

if __name__ == "__main__":
    asyncio.run(activate_models())
