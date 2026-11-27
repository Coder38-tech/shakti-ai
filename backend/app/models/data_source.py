from sqlalchemy import Column, String, DateTime, Integer
from sqlalchemy.sql import func
from app.core.database import Base
import uuid

class DataSourceModel(Base):
    __tablename__ = "data_sources"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False, unique=True)
    organization = Column(String, nullable=False)
    url = Column(String, nullable=True)
    version = Column(String, nullable=True)
    license = Column(String, nullable=True)
    last_ingested = Column(DateTime(timezone=True), nullable=True)
    status = Column(String, default="ACTIVE")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class DataIngestionRunModel(Base):
    __tablename__ = "data_ingestion_runs"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_name = Column(String, nullable=False, index=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    records_processed = Column(Integer, default=0)
    records_inserted = Column(Integer, default=0)
    records_updated = Column(Integer, default=0)
    records_failed = Column(Integer, default=0)
    status = Column(String, default="RUNNING") # RUNNING, COMPLETED, FAILED
    error_message = Column(String, nullable=True)
