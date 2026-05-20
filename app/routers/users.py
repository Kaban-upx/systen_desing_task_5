from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.models import User
from app.models.schemas import UserCreate, UserResponse
from app.services.cache import cache_get, cache_set, cache_delete_pattern
from app.config import settings
from app.middleware.rate_limiter import search_limiter

router = APIRouter()

CACHE_KEY_USER_LOGIN = "user:login:{login}"
CACHE_KEY_USER_SEARCH = "user:search:{mask}"


@router.post("/", response_model=UserResponse, status_code=201)
async def create_user(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Create a new user."""
    existing = await db.scalar(select(User).where(User.login == payload.login))
    if existing:
        raise HTTPException(status_code=409, detail="Login already taken")

    user = User(**payload.model_dump())
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # Invalidate search cache (new user might appear in searches)
    await cache_delete_pattern("user:search:*")

    return user


@router.get("/by-login/{login}", response_model=UserResponse)
async def get_user_by_login(login: str, db: AsyncSession = Depends(get_db)):
    """
    Get user by exact login.
    Cache-Aside: TTL 120s — user profiles change rarely.
    """
    cache_key = CACHE_KEY_USER_LOGIN.format(login=login)
    cached = await cache_get(cache_key)
    if cached:
        return cached

    user = await db.scalar(select(User).where(User.login == login))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    data = UserResponse.model_validate(user).model_dump()
    await cache_set(cache_key, data, settings.USER_CACHE_TTL)
    return data


@router.get("/search", response_model=list[UserResponse], dependencies=[Depends(search_limiter)])
async def search_users(
    name: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Search users by first/last name mask (case-insensitive).
    Rate limited: 30 req/min (Token Bucket).
    Cache-Aside: TTL 120s.
    """
    mask = name.strip().lower()
    cache_key = CACHE_KEY_USER_SEARCH.format(mask=mask)
    cached = await cache_get(cache_key)
    if cached:
        return cached

    pattern = f"%{mask}%"
    from sqlalchemy import or_, func as sqlfunc
    users = (await db.scalars(
        select(User).where(
            or_(
                sqlfunc.lower(User.first_name).like(pattern),
                sqlfunc.lower(User.last_name).like(pattern),
                (sqlfunc.lower(User.first_name) + " " + sqlfunc.lower(User.last_name)).like(pattern),
            )
        ).limit(50)
    )).all()

    result = [UserResponse.model_validate(u).model_dump() for u in users]
    await cache_set(cache_key, result, settings.USER_CACHE_TTL)
    return result
