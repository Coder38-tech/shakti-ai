from abc import ABC, abstractmethod
from typing import List, Dict, Any

class DataIngestionProvider(ABC):
    @abstractmethod
    async def fetch_latest_data(self) -> List[Dict[str, Any]]:
        pass
        
    @abstractmethod
    async def fetch_historical_data(self, storm_id: str) -> List[Dict[str, Any]]:
        pass

class IBTrACSProvider(DataIngestionProvider):
    async def fetch_latest_data(self) -> List[Dict[str, Any]]:
        # Stub for NOAA IBTrACS integration
        return []
        
    async def fetch_historical_data(self, storm_id: str) -> List[Dict[str, Any]]:
        return []

class IMDBestTrackProvider(DataIngestionProvider):
    async def fetch_latest_data(self) -> List[Dict[str, Any]]:
        # Stub for IMD Best Track integration
        return []
        
    async def fetch_historical_data(self, storm_id: str) -> List[Dict[str, Any]]:
        return []

class MOSDACProvider(DataIngestionProvider):
    async def fetch_latest_data(self) -> List[Dict[str, Any]]:
        # Stub for MOSDAC meteorological data
        return []
        
    async def fetch_historical_data(self, storm_id: str) -> List[Dict[str, Any]]:
        return []
