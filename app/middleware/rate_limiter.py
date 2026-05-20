"""
Token Bucket Rate Limiter implemented with Redis.

Algorithm:
- Each client has a "bucket" with a max capacity of tokens.
- Tokens are added at a fixed refill rate (per second).
- Each request consumes 1 token.
- If bucket is empty → 429 Too Many Requests.

This is stored as two Redis keys per client:
  - rl:{key}:tokens  — current token count (float)
  - rl:{key}:ts      — last refill timestamp (unix float)
"""

import time
import math
from fastapi import Request, HTTPException
from app.redis_client import get_redis


class TokenBucketLimiter:
    def __init__(self, capacity: int, refill_rate: float, key_prefix: str = "default"):
        """
        :param capacity: Maximum tokens in bucket (burst limit)
        :param refill_rate: Tokens added per second
        :param key_prefix: Prefix to namespace different limiters
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.key_prefix = key_prefix

    def _get_client_key(self, request: Request) -> str:
        # Use client IP as identifier (in prod: use user_id from JWT)
        client_ip = request.client.host if request.client else "unknown"
        return f"rl:{self.key_prefix}:{client_ip}"

    async def __call__(self, request: Request):
        redis = await get_redis()
        key_tokens = self._get_client_key(request) + ":tokens"
        key_ts = self._get_client_key(request) + ":ts"

        now = time.time()

        # Lua script for atomic token bucket update
        lua_script = """
local tokens_key = KEYS[1]
local ts_key = KEYS[2]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local tokens = tonumber(redis.call('GET', tokens_key))
local last_ts = tonumber(redis.call('GET', ts_key))

if tokens == nil then
    tokens = capacity
    last_ts = now
end

-- Refill tokens based on elapsed time
local elapsed = now - last_ts
local refill = elapsed * refill_rate
tokens = math.min(capacity, tokens + refill)

local allowed = 0
if tokens >= 1 then
    tokens = tokens - 1
    allowed = 1
end

-- Store updated state with TTL (capacity / refill_rate * 2 seconds)
local ttl = math.ceil(capacity / refill_rate * 2)
redis.call('SET', tokens_key, tokens, 'EX', ttl)
redis.call('SET', ts_key, now, 'EX', ttl)

return {allowed, math.floor(tokens), math.ceil((capacity - tokens) / refill_rate)}
"""
        result = await redis.eval(
            lua_script,
            2,
            key_tokens, key_ts,
            self.capacity, self.refill_rate, now
        )

        allowed, remaining, reset_in = int(result[0]), int(result[1]), int(result[2])

        # Always set rate limit headers
        request.state.rl_limit = self.capacity
        request.state.rl_remaining = remaining
        request.state.rl_reset = math.ceil(now) + reset_in

        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Too Many Requests. Please slow down.",
                headers={
                    "X-RateLimit-Limit": str(self.capacity),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(request.state.rl_reset),
                    "Retry-After": str(reset_in),
                },
            )


# Pre-configured limiter instances
search_limiter = TokenBucketLimiter(
    capacity=30,
    refill_rate=0.5,  # 30 req/min
    key_prefix="search",
)

products_list_limiter = TokenBucketLimiter(
    capacity=60,
    refill_rate=1.0,  # 60 req/min
    key_prefix="products",
)

cart_limiter = TokenBucketLimiter(
    capacity=20,
    refill_rate=0.33,  # 20 req/min
    key_prefix="cart",
)
