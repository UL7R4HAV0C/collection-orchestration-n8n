import asyncpg
import os
from typing import Optional

_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            os.environ["DATABASE_URL"], min_size=2, max_size=10
        )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


# A loan has one row per EMI cycle. This picks the newest one; $1 is the loan id.
LATEST_CASE = """(
    SELECT id FROM case_state WHERE loan_id = $1
    ORDER BY emi_due_date DESC NULLS LAST, created_at DESC LIMIT 1
)"""
