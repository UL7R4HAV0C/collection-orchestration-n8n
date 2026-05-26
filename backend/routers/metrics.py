from fastapi import APIRouter
from db import get_pool

router = APIRouter()


@router.get("/metrics")
async def get_metrics():
    pool = await get_pool()

    total = await pool.fetchval("SELECT COUNT(*) FROM case_state")

    by_status_rows = await pool.fetch(
        "SELECT case_status, COUNT(*) AS count FROM case_state GROUP BY case_status"
    )

    high_risk = await pool.fetchval(
        "SELECT COUNT(*) FROM case_state WHERE risk_priority = 'HIGH'"
    )

    closed_this_week = await pool.fetchval(
        """SELECT COUNT(*) FROM case_state
           WHERE case_status = 'CLOSED'
           AND case_closed_at >= NOW() - INTERVAL '7 days'"""
    )

    return {
        "total": total,
        "by_status": {r["case_status"]: r["count"] for r in by_status_rows},
        "high_risk": high_risk,
        "closed_this_week": closed_this_week,
    }
