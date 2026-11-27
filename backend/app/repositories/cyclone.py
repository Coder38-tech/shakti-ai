from typing import List, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.repositories.base import BaseRepository

class RepositoryCyclone(BaseRepository[CycloneModel]):
    async def get_with_observations(self, db: AsyncSession, id: str) -> Optional[CycloneModel]:
        result = await db.execute(
            select(self.model)
            .options(selectinload(self.model.observations))
            .filter(self.model.id == id)
        )
        return result.scalars().first()

    async def get_active_cyclones(self, db: AsyncSession) -> List[CycloneModel]:
        result = await db.execute(
            select(self.model).filter(self.model.is_active == True)
        )
        return list(result.scalars().all())

    async def get_latest_prior_observation(
        self,
        db: AsyncSession,
        cyclone_id: str,
        before_timestamp: Optional[datetime] = None
    ) -> Optional[CycloneObservationModel]:
        """
        Retrieves the latest valid observation strictly prior to before_timestamp for the given cyclone_id.
        Preserves isolation between cyclones and prevents future-observation leakage.
        """
        import math
        query = select(CycloneObservationModel).filter(
            CycloneObservationModel.cyclone_id == cyclone_id,
            CycloneObservationModel.latitude.isnot(None),
            CycloneObservationModel.longitude.isnot(None),
            CycloneObservationModel.latitude >= -90.0,
            CycloneObservationModel.latitude <= 90.0,
            CycloneObservationModel.longitude >= -180.0,
            CycloneObservationModel.longitude <= 180.0
        )
        if before_timestamp is not None:
            query = query.filter(CycloneObservationModel.timestamp < before_timestamp)

        query = query.order_by(CycloneObservationModel.timestamp.desc())
        result = await db.execute(query)
        for obs in result.scalars().all():
            if obs.latitude is not None and obs.longitude is not None:
                if not (math.isnan(obs.latitude) or math.isnan(obs.longitude) or math.isinf(obs.latitude) or math.isinf(obs.longitude)):
                    return obs
        return None

cyclone = RepositoryCyclone(CycloneModel)

