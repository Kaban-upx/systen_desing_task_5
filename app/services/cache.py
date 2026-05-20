"""
Caching Service — Cache-Aside (Lazy Loading) pattern.

Flow:
  1. Check Redis cache by key.
  2. If HIT — return cached data (update hit counter).
  3. If MISS — fetch from DB, store in Redis with TTL, return.

Invalidation:
  - On product create/update: delete product list cache + specific product cache.
  - On cart update: delete user's cart cache.
  - TTL-based expiry as safety net.

Cache key schema:
  product:list              — full product list
  product:{id}              — single product
  user:{login}              — user by login
  user:search:{mask}        — search results
  cart:{user_id}            — user's cart
"""

import json
from typing import Any, Optional
from app.redis_client import get_redis
import logging

logger = logging.getLogger(__name__)

# Metric counters (stored in Redis)
CACHE_HIT_KEY = "metrics:cache:hits"
CACHE_MISS_KEY = "metrics:cache:misses"


async def cache_get(key: str) -> Optional[Any]:
    redis = await get_redis()
    data = await redis.get(key)
    if data:
        await redis.incr(CACHE_HIT_KEY)
        logger.debug(f"Cache HIT: {key}")
        return json.loads(data)
    await redis.incr(CACHE_MISS_KEY)
    logger.debug(f"Cache MISS: {key}")
    return None


async def cache_set(key: str, value: Any, ttl: int) -> None:
    redis = await get_redis()
    await redis.set(key, json.dumps(value, default=str), ex=ttl)


async def cache_delete(*keys: str) -> None:
    redis = await get_redis()
    if keys:
        await redis.delete(*keys)
        logger.debug(f"Cache INVALIDATED: {keys}")


async def cache_delete_pattern(pattern: str) -> None:
    """Delete all keys matching a pattern (use sparingly)."""
    redis = await get_redis()
    keys = await redis.keys(pattern)
    if keys:
        await redis.delete(*keys)
        logger.debug(f"Cache INVALIDATED pattern {pattern}: {len(keys)} keys")


async def get_cache_stats() -> dict:
    redis = await get_redis()
    hits = int(await redis.get(CACHE_HIT_KEY) or 0)
    misses = int(await redis.get(CACHE_MISS_KEY) or 0)
    total = hits + misses
    hit_rate = round(hits / total * 100, 2) if total > 0 else 0
    return {
        "hits": hits,
        "misses": misses,
        "total": total,
        "hit_rate_percent": hit_rate,
    }
