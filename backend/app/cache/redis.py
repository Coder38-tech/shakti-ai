import redis.asyncio as redis
from typing import Optional
import json
from app.core.config import settings
from app.core.logging import logger

class RedisCache:
    def __init__(self):
        self.redis: Optional[redis.Redis] = None

    async def connect(self):
        try:
            self.redis = redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=0.5, socket_timeout=0.5)
            await self.redis.ping()
            logger.info("Connected to Redis successfully.")
        except Exception as e:
            logger.warning(f"Redis not available ({str(e)}). Running in cacheless mode.")
            self.redis = None

    async def disconnect(self):
        if self.redis:
            await self.redis.close()

    async def get(self, key: str) -> Optional[dict]:
        if not self.redis:
            return None
        data = await self.redis.get(key)
        return json.loads(data) if data else None

    async def set(self, key: str, value: dict, ttl_seconds: int = 3600):
        if not self.redis:
            return
        await self.redis.set(key, json.dumps(value), ex=ttl_seconds)

    async def delete(self, key: str):
        if not self.redis:
            return
        await self.redis.delete(key)

    async def invalidate_pattern(self, pattern: str):
        if not self.redis:
            return
        keys = await self.redis.keys(pattern)
        if keys:
            await self.redis.delete(*keys)

cache = RedisCache()
