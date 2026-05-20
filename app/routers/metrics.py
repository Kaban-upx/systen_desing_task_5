from fastapi import APIRouter
from app.services.cache import get_cache_stats
from app.redis_client import get_redis

router = APIRouter()


@router.get("/cache")
async def cache_metrics():
    """
    Returns cache hit/miss statistics.
    Use this to measure caching effectiveness (hit rate).
    """
    return await get_cache_stats()


@router.get("/redis-info")
async def redis_info():
    """Basic Redis memory and keyspace info."""
    redis = await get_redis()
    info = await redis.info("memory")
    keyspace = await redis.info("keyspace")
    return {
        "used_memory_human": info.get("used_memory_human"),
        "keyspace": keyspace,
    }
