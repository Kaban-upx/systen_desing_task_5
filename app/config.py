from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://shop:shop@postgres:5432/shop"
    REDIS_URL: str = "redis://redis:6379/0"

    # Cache TTLs (seconds)
    PRODUCTS_CACHE_TTL: int = 300       # 5 min — product list changes rarely
    PRODUCT_DETAIL_CACHE_TTL: int = 60  # 1 min — individual product
    USER_CACHE_TTL: int = 120           # 2 min — user profile
    CART_CACHE_TTL: int = 30            # 30 sec — cart is dynamic

    # Rate limiting (Token Bucket)
    RATE_LIMIT_SEARCH_CAPACITY: int = 30     # max tokens
    RATE_LIMIT_SEARCH_REFILL: float = 0.5   # tokens per second (30/min)
    RATE_LIMIT_DEFAULT_CAPACITY: int = 60
    RATE_LIMIT_DEFAULT_REFILL: float = 1.0  # 60/min

    class Config:
        env_file = ".env"


settings = Settings()
