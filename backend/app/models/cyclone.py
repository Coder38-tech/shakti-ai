from sqlalchemy import Column, String, Float, Boolean, DateTime, ForeignKey, Integer, CheckConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid

class CycloneModel(Base):
    __tablename__ = "cyclones"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    external_id = Column(String, nullable=True, unique=True, index=True) # e.g. IMD ID
    name = Column(String, nullable=True)
    basin = Column(String, nullable=False, index=True)
    season = Column(Integer, nullable=True, index=True)
    source = Column(String, nullable=False) # IMD, NOAA, etc.
    current_category = Column(String, nullable=False)
    start_time = Column(DateTime(timezone=True), nullable=True)
    end_time = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True)
    status = Column(String, default="MONITORING") # MONITORING, DISSIPATED
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    observations = relationship("CycloneObservationModel", back_populates="cyclone", cascade="all, delete-orphan")
    predictions = relationship("PredictionModel", back_populates="cyclone", cascade="all, delete-orphan")


class CycloneObservationModel(Base):
    __tablename__ = "cyclone_observations"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    cyclone_id = Column(String, ForeignKey("cyclones.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    maximum_wind = Column(Float, nullable=False) # km/h or knots
    central_pressure = Column(Float, nullable=True) # hPa
    movement_direction = Column(Float, nullable=True) # degrees
    movement_speed = Column(Float, nullable=True) # km/h
    source = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    cyclone = relationship("CycloneModel", back_populates="observations")

    __table_args__ = (
        CheckConstraint('latitude >= -90 AND latitude <= 90', name='check_valid_latitude'),
        CheckConstraint('longitude >= -180 AND longitude <= 180', name='check_valid_longitude'),
        CheckConstraint('maximum_wind >= 0', name='check_positive_wind'),
        Index('idx_observation_cyclone_time', 'cyclone_id', 'timestamp')
    )
