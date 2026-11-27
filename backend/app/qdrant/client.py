import uuid
from typing import List, Dict, Any
from qdrant_client import AsyncQdrantClient
from qdrant_client.http.models import Distance, VectorParams, PointStruct
from app.core.config import settings
from app.core.logging import logger

class QdrantService:
    def __init__(self):
        # Allow disabling Qdrant if no URL is provided, similar to Redis
        self.enabled = bool(settings.QDRANT_URL)
        if self.enabled:
            self.client = AsyncQdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY if settings.QDRANT_API_KEY else None
            )
        else:
            self.client = None

    async def initialize_collection(self, collection_name: str = "official_cyclone_knowledge", vector_size: int = 384):
        if not self.enabled:
            logger.warning("Qdrant is disabled. Skipping collection initialization.")
            return

        try:
            collections = await self.client.get_collections()
            exists = any(c.name == collection_name for c in collections.collections)
            if not exists:
                await self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE)
                )
                logger.info(f"Created Qdrant collection: {collection_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Qdrant collection: {str(e)}")

    async def search(self, collection_name: str, query_vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        if not self.enabled:
            return []
        try:
            results = await self.client.search(
                collection_name=collection_name,
                query_vector=query_vector,
                limit=limit
            )
            return [{"id": hit.id, "score": hit.score, "payload": hit.payload} for hit in results]
        except Exception as e:
            logger.error(f"Qdrant search failed: {str(e)}")
            return []

qdrant_service = QdrantService()
