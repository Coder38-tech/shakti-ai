from sqlalchemy import Column, String, Float, Boolean, DateTime, ForeignKey, Integer, CheckConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid

class PredictionModel(Base):
    __tablename__ = "predictions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    cyclone_id = Column(String, ForeignKey("cyclones.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name = Column(String, ForeignKey("model_registry.model_name"), nullable=False, index=True)
    model_version = Column(String, nullable=False)
    prediction_type = Column(String, nullable=False, index=True) # TRACK, INTENSITY, RI
    prediction_timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    cyclone = relationship("CycloneModel", back_populates="predictions")
    track_points = relationship("TrackPredictionModel", back_populates="prediction", cascade="all, delete-orphan")
    intensity_data = relationship("IntensityPredictionModel", back_populates="prediction", uselist=False, cascade="all, delete-orphan")
    ri_data = relationship("RIPredictionModel", back_populates="prediction", uselist=False, cascade="all, delete-orphan")


class TrackPredictionModel(Base):
    __tablename__ = "track_predictions"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    prediction_id = Column(String, ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False, index=True)
    lead_hours = Column(Integer, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    confidence = Column(Float, nullable=True)

    prediction = relationship("PredictionModel", back_populates="track_points")

    __table_args__ = (
        CheckConstraint('latitude >= -90 AND latitude <= 90', name='check_track_latitude'),
        CheckConstraint('longitude >= -180 AND longitude <= 180', name='check_track_longitude'),
    )


class IntensityPredictionModel(Base):
    __tablename__ = "intensity_predictions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    prediction_id = Column(String, ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False, unique=True)
    maximum_sustained_wind_kmh = Column(Float, nullable=False)
    central_pressure_hpa = Column(Float, nullable=True)
    classification = Column(String, nullable=False)
    confidence = Column(Float, nullable=True)

    prediction = relationship("PredictionModel", back_populates="intensity_data")
    
    __table_args__ = (
        CheckConstraint('maximum_sustained_wind_kmh >= 0', name='check_intensity_wind'),
    )

class RIPredictionModel(Base):
    __tablename__ = "ri_predictions"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    prediction_id = Column(String, ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False, unique=True)
    risk_probability = Column(Float, nullable=False)
    classification = Column(String, nullable=False)
    confidence = Column(Float, nullable=True)
    
    prediction = relationship("PredictionModel", back_populates="ri_data")
    
    __table_args__ = (
        CheckConstraint('risk_probability >= 0 AND risk_probability <= 1', name='check_ri_prob'),
    )
