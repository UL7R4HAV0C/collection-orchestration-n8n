from fastapi import APIRouter, HTTPException
from db import get_pool

router = APIRouter()

_SUMMARY_COLS = """
    loan_id, customer_name, customer_phone, emi_amount,
    case_status, risk_priority, bounce_date, created_at, updated_at,
    nach_return_code, reason_code, ocr_classification, field_agent_name,
    CASE
        WHEN bounce_date IS NOT NULL
        THEN (CURRENT_DATE - bounce_date::date)
        ELSE NULL
    END AS days_since_bounce
"""


@router.get("/cases")
async def list_cases():
    pool = await get_pool()
    rows = await pool.fetch(
        f"SELECT {_SUMMARY_COLS} FROM case_state ORDER BY updated_at DESC"
    )
    return [dict(r) for r in rows]


@router.get("/cases/{loan_id}")
async def get_case(loan_id: str):
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT * FROM case_state WHERE loan_id = $1", loan_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")
    return dict(row)
