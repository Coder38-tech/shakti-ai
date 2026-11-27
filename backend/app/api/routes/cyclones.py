from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.repositories.cyclone import cyclone as cyclone_repo
from app.schemas.cyclone import CycloneResponse

router = APIRouter()

@router.get("/", response_model=List[CycloneResponse])
async def get_cyclones(
    active_only: bool = Query(default=False, description="Filter for active cyclones only"),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve all cyclones (or active only) with their latest observation from database."""
    try:
        if active_only:
            cyclones_list = await cyclone_repo.get_active_cyclones(db)
        else:
            cyclones_list = await cyclone_repo.get_multi(db)
    except Exception as e:
        # Fallback for empty or newly initialized database
        return []

    response = []
    for c in cyclones_list:
        try:
            full_cyclone = await cyclone_repo.get_with_observations(db, c.id)
            latest_obs = None
            if full_cyclone and full_cyclone.observations:
                latest_obs = sorted(full_cyclone.observations, key=lambda o: o.timestamp, reverse=True)[0]
        except Exception:
            latest_obs = None

        item = CycloneResponse(
            id=c.id,
            name=c.name,
            basin=c.basin,
            current_category=c.current_category,
            is_active=c.is_active,
            created_at=c.created_at,
            updated_at=c.updated_at,
            wind_speed=latest_obs.maximum_wind if latest_obs else None,
            pressure=latest_obs.central_pressure if latest_obs else None,
            latitude=latest_obs.latitude if latest_obs else None,
            longitude=latest_obs.longitude if latest_obs else None,
            movement_direction=latest_obs.movement_direction if latest_obs else None,
            movement_speed=latest_obs.movement_speed if latest_obs else None,
        )
        response.append(item)

    return response

@router.get("/{cyclone_id}", response_model=CycloneResponse)
async def get_cyclone(
    cyclone_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Retrieve details and latest observation for a specific cyclone."""
    try:
        c = await cyclone_repo.get_with_observations(db, cyclone_id)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error retrieving cyclone: {str(e)}"
        )

    if not c:
        raise HTTPException(
            status_code=404,
            detail=f"Cyclone with ID '{cyclone_id}' not found."
        )

    latest_obs = None
    if c.observations:
        latest_obs = sorted(c.observations, key=lambda o: o.timestamp, reverse=True)[0]

    return CycloneResponse(
        id=c.id,
        name=c.name,
        basin=c.basin,
        current_category=c.current_category,
        is_active=c.is_active,
        created_at=c.created_at,
        updated_at=c.updated_at,
        wind_speed=latest_obs.maximum_wind if latest_obs else None,
        pressure=latest_obs.central_pressure if latest_obs else None,
        latitude=latest_obs.latitude if latest_obs else None,
        longitude=latest_obs.longitude if latest_obs else None,
        movement_direction=latest_obs.movement_direction if latest_obs else None,
        movement_speed=latest_obs.movement_speed if latest_obs else None,
    )
