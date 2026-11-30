from typing import List, Optional, Tuple
from datetime import datetime, timezone
import math
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.repositories.base import BaseRepository


def _ensure_utc(dt: Optional[datetime]) -> datetime:
    """Normalize datetimes for safe chronological comparisons across naive/aware values."""
    if dt is None:
        return datetime.min.replace(tzinfo=timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class RepositoryCyclone(BaseRepository[CycloneModel]):
    async def get_with_observations(self, db: AsyncSession, id: str) -> Optional[CycloneModel]:
        result = await db.execute(
            select(self.model)
            .options(selectinload(self.model.observations))
            .filter(self.model.id == id)
        )
        return result.scalars().first()

    async def get_active_cyclones(
        self, db: AsyncSession, *, skip: int = 0, limit: int = 100
    ) -> List[CycloneModel]:
        result = await db.execute(
            select(self.model)
            .filter(self.model.is_active.is_(True))
            .order_by(self.model.updated_at.desc(), self.model.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_cyclones_with_latest_observation(
        self,
        db: AsyncSession,
        *,
        active_only: bool = False,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Tuple[CycloneModel, Optional[CycloneObservationModel]]]:
        """
        Retrieve cyclones with their single latest observation in two queries (no N+1,
        no lazy-loading in async context).
        """
        stmt = select(self.model)
        if active_only:
            stmt = stmt.filter(self.model.is_active.is_(True))

        stmt = (
            stmt.order_by(
                self.model.is_active.desc(),
                self.model.updated_at.desc(),
                self.model.created_at.desc(),
            )
            .offset(skip)
            .limit(limit)
        )
        cyclones = list((await db.execute(stmt)).scalars().all())
        if not cyclones:
            return []

        cyclone_ids = [c.id for c in cyclones]
        ranked_obs = (
            select(
                CycloneObservationModel.id.label("obs_id"),
                func.row_number()
                .over(
                    partition_by=CycloneObservationModel.cyclone_id,
                    order_by=(
                        CycloneObservationModel.timestamp.desc(),
                        CycloneObservationModel.created_at.desc(),
                    ),
                )
                .label("rn"),
            )
            .filter(CycloneObservationModel.cyclone_id.in_(cyclone_ids))
            .subquery()
        )
        obs_stmt = select(CycloneObservationModel).join(
            ranked_obs,
            and_(
                CycloneObservationModel.id == ranked_obs.c.obs_id,
                ranked_obs.c.rn == 1,
            ),
        )
        obs_rows = (await db.execute(obs_stmt)).scalars().all()
        latest_by_cyclone = {obs.cyclone_id: obs for obs in obs_rows}

        return [(c, latest_by_cyclone.get(c.id)) for c in cyclones]

    async def get_active_cyclones_with_observation_summary(
        self,
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Tuple[CycloneModel, Optional[CycloneObservationModel], int]]:
        """
        Retrieve active cyclones together with their latest observation and total
        observation count in constant queries (no N+1 queries or full-history loading).
        """
        rows = await self.get_cyclones_with_latest_observation(
            db, active_only=True, skip=skip, limit=limit
        )
        if not rows:
            return []

        cyclone_ids = [c.id for c, _ in rows]
        count_stmt = (
            select(
                CycloneObservationModel.cyclone_id,
                func.count(CycloneObservationModel.id),
            )
            .filter(CycloneObservationModel.cyclone_id.in_(cyclone_ids))
            .group_by(CycloneObservationModel.cyclone_id)
        )
        count_rows = (await db.execute(count_stmt)).all()
        counts_by_cyclone = {cid: int(cnt) for cid, cnt in count_rows}

        return [(c, latest_obs, counts_by_cyclone.get(c.id, 0)) for c, latest_obs in rows]

    async def get_with_latest_observation(
        self, db: AsyncSession, id: str
    ) -> Optional[Tuple[CycloneModel, Optional[CycloneObservationModel]]]:
        """Retrieve a single cyclone and its latest observation without loading full history."""
        c = await self.get(db, id)
        if c is None:
            return None

        obs_result = await db.execute(
            select(CycloneObservationModel)
            .filter(CycloneObservationModel.cyclone_id == id)
            .order_by(
                CycloneObservationModel.timestamp.desc(),
                CycloneObservationModel.created_at.desc(),
            )
            .limit(1)
        )
        return c, obs_result.scalars().first()

    @staticmethod
    def select_latest_observation(
        observations: Optional[List[CycloneObservationModel]],
    ) -> Optional[CycloneObservationModel]:
        """Safely pick the latest observation from a preloaded collection."""
        if not observations:
            return None
        return max(
            observations,
            key=lambda o: (_ensure_utc(o.timestamp), _ensure_utc(o.created_at)),
        )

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

