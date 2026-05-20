from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.routers import users, products, cart, metrics
from app.database import engine, Base
from app.redis_client import get_redis
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    redis = await get_redis()
    logger.info("Database and Redis initialized")
    yield
    # Shutdown
    await engine.dispose()
    await redis.aclose()


app = FastAPI(
    title="Shop API (Ozon-like)",
    description="REST API for online shop with caching and rate limiting",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(products.router, prefix="/api/v1/products", tags=["Products"])
app.include_router(cart.router, prefix="/api/v1/cart", tags=["Cart"])
app.include_router(metrics.router, prefix="/api/v1/metrics", tags=["Metrics"])


@app.get("/health")
async def health():
    return {"status": "ok"}
