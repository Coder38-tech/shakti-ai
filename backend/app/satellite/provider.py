from abc import ABC, abstractmethod
from typing import Dict, Any, List
from pydantic import BaseModel
from datetime import datetime

class SatelliteImageMetadata(BaseModel):
    source: str
    channel: str
    timestamp: datetime
    processing_status: str
    download_url: str
    metadata: Dict[str, Any]

class SatelliteProvider(ABC):
    @abstractmethod
    async def get_latest_image(self, channel: str) -> SatelliteImageMetadata:
        pass

    @abstractmethod
    async def get_historical_image(self, timestamp: datetime, channel: str) -> SatelliteImageMetadata:
        pass

class INSAT3DProvider(SatelliteProvider):
    async def get_latest_image(self, channel: str) -> SatelliteImageMetadata:
        # Stub implementation
        return SatelliteImageMetadata(
            source="INSAT-3D",
            channel=channel,
            timestamp=datetime.utcnow(),
            processing_status="AVAILABLE",
            download_url="https://mosdac.gov.in/stub/insat3d/latest.tif",
            metadata={"resolution": "1km"}
        )

    async def get_historical_image(self, timestamp: datetime, channel: str) -> SatelliteImageMetadata:
        return SatelliteImageMetadata(
            source="INSAT-3D",
            channel=channel,
            timestamp=timestamp,
            processing_status="ARCHIVED",
            download_url=f"https://mosdac.gov.in/stub/insat3d/{timestamp.isoformat()}.tif",
            metadata={"resolution": "1km", "historical": True}
        )

class INSAT3DRProvider(SatelliteProvider):
    async def get_latest_image(self, channel: str) -> SatelliteImageMetadata:
        return SatelliteImageMetadata(
            source="INSAT-3DR",
            channel=channel,
            timestamp=datetime.utcnow(),
            processing_status="AVAILABLE",
            download_url="https://mosdac.gov.in/stub/insat3dr/latest.tif",
            metadata={"resolution": "1km"}
        )

    async def get_historical_image(self, timestamp: datetime, channel: str) -> SatelliteImageMetadata:
        return SatelliteImageMetadata(
            source="INSAT-3DR",
            channel=channel,
            timestamp=timestamp,
            processing_status="ARCHIVED",
            download_url=f"https://mosdac.gov.in/stub/insat3dr/{timestamp.isoformat()}.tif",
            metadata={"resolution": "1km", "historical": True}
        )
