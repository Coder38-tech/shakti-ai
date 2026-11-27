import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import text
from app.core.database import AsyncSessionLocal
from app.models.data_source import DataSourceModel
from app.models.registry import ModelRegistryModel
from app.models.cyclone import CycloneModel, CycloneObservationModel
import app.models.prediction # Ensure relationships map properly
from app.core.logging import logger

async def seed_data():
    logger.info("Starting data seeding...")
    async with AsyncSessionLocal() as db:
        # Check if sources exist
        result = await db.execute(text("SELECT COUNT(*) FROM data_sources"))
        count = result.scalar()
        if count == 0:
            sources = [
                DataSourceModel(name="IMD Best Track", organization="India Meteorological Department", status="ACTIVE"),
                DataSourceModel(name="NOAA IBTrACS", organization="NOAA", status="ACTIVE"),
                DataSourceModel(name="MOSDAC INSAT", organization="ISRO", status="ACTIVE"),
            ]
            db.add_all(sources)
            await db.commit()
            logger.info("Seeded data sources.")

    # Seed Model Registry (Not Trained state)
        result = await db.execute(text("SELECT COUNT(*) FROM model_registry"))
        count = result.scalar()
        if count == 0:
            models = [
                ModelRegistryModel(model_name="CenterDetection-v1", version="1.0.0", task="CENTER_DETECTION", framework="PyTorch", status="NOT_TRAINED"),
                ModelRegistryModel(model_name="IntensityEstimation-v1", version="1.0.0", task="INTENSITY", framework="PyTorch", status="NOT_TRAINED"),
                ModelRegistryModel(model_name="TrackForecasting-v1", version="1.0.0", task="TRACK", framework="PyTorch", status="NOT_TRAINED"),
                ModelRegistryModel(model_name="RIPrediction-v1", version="1.0.0", task="RI", framework="PyTorch", status="NOT_TRAINED"),
            ]
            db.add_all(models)
            await db.commit()
            logger.info("Seeded model registry with NOT_TRAINED models.")

        # Seed Mock Cyclone for UI Demo
        await db.execute(text("DELETE FROM cyclone_observations"))
        await db.execute(text("DELETE FROM cyclones"))
        await db.commit()
        
        if True:
            from app.models.cyclone import CycloneModel, CycloneObservationModel
            from datetime import datetime
            
            demo_cyclone = CycloneModel(
                id="BOB-01-2026",
                external_id="DEMO-1",
                name="TEST-STORM (DB)",
                basin="Bay of Bengal",
                season=2026,
                source="IMD Best Track",
                current_category="Very Severe Cyclonic Storm",
                start_time=datetime.now(),
                is_active=True
            )
            db.add(demo_cyclone)
            await db.commit()
            
            obs = CycloneObservationModel(
                cyclone_id="BOB-01-2026",
                timestamp=datetime.now(),
                latitude=15.5,
                longitude=85.2,
                maximum_wind=145.0,
                central_pressure=980.0,
                source="IMD"
            )
            db.add(obs)
            await db.commit()
            logger.info("Seeded demo cyclone from SQLite.")

    logger.info("Data seeding complete.")

if __name__ == "__main__":
    asyncio.run(seed_data())
