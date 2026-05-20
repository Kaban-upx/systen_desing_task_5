from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.models import Product
from app.models.schemas import ProductCreate, ProductResponse
from app.services.cache import cache_get, cache_set, cache_delete, cache_delete_pattern
from app.config import settings
from app.middleware.rate_limiter import products_list_limiter

router = APIRouter()

CACHE_KEY_PRODUCT_LIST = "product:list"
CACHE_KEY_PRODUCT = "product:{id}"


@router.post("/", response_model=ProductResponse, status_code=201)
async def create_product(payload: ProductCreate, db: AsyncSession = Depends(get_db)):
    """
    Create a new product.
    Invalidates the product list cache (Write-Invalidate strategy).
    """
    product = Product(**payload.model_dump())
    db.add(product)
    await db.commit()
    await db.refresh(product)

    # Invalidate list cache — stale after new product added
    await cache_delete(CACHE_KEY_PRODUCT_LIST)

    return product


@router.get("/", response_model=list[ProductResponse], dependencies=[Depends(products_list_limiter)])
async def list_products(db: AsyncSession = Depends(get_db)):
    """
    Get all products.
    Cache-Aside with TTL=300s.
    Rate limited: 60 req/min (Token Bucket).
    This is a HOT PATH — most visited endpoint.
    """
    cached = await cache_get(CACHE_KEY_PRODUCT_LIST)
    if cached:
        return cached

    products = (await db.scalars(select(Product).order_by(Product.created_at.desc()))).all()
    result = [ProductResponse.model_validate(p).model_dump() for p in products]
    await cache_set(CACHE_KEY_PRODUCT_LIST, result, settings.PRODUCTS_CACHE_TTL)
    return result


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: str, db: AsyncSession = Depends(get_db)):
    """
    Get single product by ID.
    Cache-Aside with TTL=60s.
    """
    cache_key = CACHE_KEY_PRODUCT.format(id=product_id)
    cached = await cache_get(cache_key)
    if cached:
        return cached

    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    result = ProductResponse.model_validate(product).model_dump()
    await cache_set(cache_key, result, settings.PRODUCT_DETAIL_CACHE_TTL)
    return result


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str,
    payload: ProductCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Update product. Invalidates both product detail and list cache.
    """
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    for field, value in payload.model_dump().items():
        setattr(product, field, value)

    await db.commit()
    await db.refresh(product)

    # Invalidate specific product cache AND list cache
    await cache_delete(
        CACHE_KEY_PRODUCT.format(id=product_id),
        CACHE_KEY_PRODUCT_LIST,
    )

    return product
