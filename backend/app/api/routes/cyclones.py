import math
import re
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.logging import logger
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.repositories.cyclone import cyclone as cyclone_repo
from app.schemas.cyclone import CycloneResponse

router = APIRouter()

_CYCLONE_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


def _safe_float(value: Optional[float]) -> Optional[float]:
    """Return finite float values or None so NaN/Inf never breaks JSON serialization."""
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    return numeric if math.isfinite(numeric) else None


def _build_cyclone_response(
    c: CycloneModel, latest_obs: Optional[CycloneObservationModel]
) -> CycloneResponse:
    """Map a CycloneModel and its optional latest observation to CycloneResponse."""
    return CycloneResponse(
        id=c.id,
        name=c.name,
        basin=c.basin,
        current_category=c.current_category,
        is_active=bool(c.is_active) if c.is_active is not None else True,
        source=c.source,
        status=c.status,
        season=c.season,
        external_id=c.external_id,
        created_at=c.created_at,
        updated_at=c.updated_at,
        latest_observation_timestamp=latest_obs.timestamp if latest_obs else None,
        wind_speed=_safe_float(latest_obs.maximum_wind) if latest_obs else None,
        pressure=_safe_float(latest_obs.central_pressure) if latest_obs else None,
        latitude=_safe_float(latest_obs.latitude) if latest_obs else None,
        longitude=_safe_float(latest_obs.longitude) if latest_obs else None,
        movement_direction=_safe_float(latest_obs.movement_direction) if latest_obs else None,
        movement_speed=_safe_float(latest_obs.movement_speed) if latest_obs else None,
    )


@router.get("/", response_model=List[CycloneResponse])
async def get_cyclones(
    active_only: bool = Query(default=False, description="Filter for active cyclones only"),
    skip: int = Query(default=0, ge=0, description="Number of cyclone records to skip"),
    limit: int = Query(default=100, ge=1, le=500, description="Maximum number of cyclone records to return"),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve all cyclones (or active only) with their latest observation from database."""
    try:
        rows = await cyclone_repo.get_cyclones_with_latest_observation(
            db, active_only=active_only, skip=skip, limit=limit
        )
    except SQLAlchemyError as e:
        logger.exception("Database error retrieving cyclones (active_only=%s): %s", active_only, e)
        raise HTTPException(
            status_code=503,
            detail="Database error while retrieving cyclones.",
        )
    except Exception as e:
        logger.exception("Unexpected error retrieving cyclones (active_only=%s): %s", active_only, e)
        raise HTTPException(
            status_code=500,
            detail="Unexpected error while retrieving cyclones.",
        )

    return [_build_cyclone_response(c, latest_obs) for c, latest_obs in rows]


@router.get("/{cyclone_id}", response_model=CycloneResponse)
async def get_cyclone(
    cyclone_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve details and latest observation for a specific cyclone."""
    if not _CYCLONE_ID_PATTERN.match(cyclone_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid cyclone ID format.",
        )

    try:
        record = await cyclone_repo.get_with_latest_observation(db, cyclone_id)
    except SQLAlchemyError as e:
        logger.exception("Database error retrieving cyclone '%s': %s", cyclone_id, e)
        raise HTTPException(
            status_code=503,
            detail="Database error while retrieving cyclone.",
        )
    except Exception as e:
        logger.exception("Unexpected error retrieving cyclone '%s': %s", cyclone_id, e)
        raise HTTPException(
            status_code=500,
            detail="Unexpected error while retrieving cyclone.",
        )

    if not record:
        raise HTTPException(
            status_code=404,
            detail=f"Cyclone with ID '{cyclone_id}' not found.",
        )

    c, latest_obs = record
    return _build_cyclone_response(c, latest_obs)
