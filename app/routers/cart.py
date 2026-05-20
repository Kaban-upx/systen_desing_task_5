from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.models.models import CartItem, Product, User
from app.models.schemas import CartItemAdd, CartResponse, CartItemResponse
from app.services.cache import cache_get, cache_set, cache_delete
from app.config import settings
from app.middleware.rate_limiter import cart_limiter

router = APIRouter()

CACHE_KEY_CART = "cart:{user_id}"


def _cart_key(user_id: str) -> str:
    return CACHE_KEY_CART.format(user_id=user_id)


@router.post("/{user_id}/items", response_model=CartResponse, status_code=201,
             dependencies=[Depends(cart_limiter)])
async def add_to_cart(
    user_id: str,
    payload: CartItemAdd,
    db: AsyncSession = Depends(get_db),
):
    """
    Add product to user's cart.
    Rate limited: 20 req/min.
    Invalidates cart cache on write.
    """
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    product = await db.get(Product, payload.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Check if already in cart — increment quantity
    existing = await db.scalar(
        select(CartItem).where(
            CartItem.user_id == user_id,
            CartItem.product_id == payload.product_id,
        )
    )
    if existing:
        existing.quantity += payload.quantity
    else:
        cart_item = CartItem(
            user_id=user_id,
            product_id=payload.product_id,
            quantity=payload.quantity,
        )
        db.add(cart_item)

    await db.commit()

    # Invalidate user's cart cache
    await cache_delete(_cart_key(user_id))

    return await _build_cart_response(user_id, db)


@router.get("/{user_id}", response_model=CartResponse)
async def get_cart(user_id: str, db: AsyncSession = Depends(get_db)):
    """
    Get user's cart with totals.
    Cache-Aside with TTL=30s — cart is dynamic but short reads are fine.
    """
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    cache_key = _cart_key(user_id)
    cached = await cache_get(cache_key)
    if cached:
        return cached

    result = await _build_cart_response(user_id, db)
    await cache_set(cache_key, result, settings.CART_CACHE_TTL)
    return result


@router.delete("/{user_id}/items/{product_id}", status_code=204)
async def remove_from_cart(
    user_id: str,
    product_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Remove item from cart and invalidate cache."""
    item = await db.scalar(
        select(CartItem).where(
            CartItem.user_id == user_id,
            CartItem.product_id == product_id,
        )
    )
    if not item:
        raise HTTPException(status_code=404, detail="Item not in cart")

    await db.delete(item)
    await db.commit()
    await cache_delete(_cart_key(user_id))


async def _build_cart_response(user_id: str, db: AsyncSession) -> dict:
    items = (await db.scalars(
        select(CartItem)
        .where(CartItem.user_id == user_id)
        .options(selectinload(CartItem.product))
    )).all()

    item_responses = [
        CartItemResponse(
            id=item.id,
            product_id=item.product_id,
            product_name=item.product.name,
            price=item.product.price,
            quantity=item.quantity,
            subtotal=round(item.product.price * item.quantity, 2),
        )
        for item in items
    ]
    total = round(sum(i.subtotal for i in item_responses), 2)
    result = CartResponse(user_id=user_id, items=item_responses, total=total)
    return result.model_dump()
