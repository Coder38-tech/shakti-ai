import asyncio
from app.core.database import engine, Base
from app.models.registry import ModelRegistryModel
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.models.data_source import DataSourceModel
import app.models.prediction

async def init():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

asyncio.run(init())
print("DB initialized!")
