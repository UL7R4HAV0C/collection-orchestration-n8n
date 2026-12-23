from fastapi import APIRouter, HTTPException

from db import LATEST_CASE, get_pool

router = APIRouter()

# One row per loan: its newest EMI cycle.
_LIST = """
    SELECT * FROM (
        SELECT DISTINCT ON (loan_id)
            loan_id, customer_name, customer_phone, emi_amount, case_status, risk_priority,
            bounce_date, nach_return_code, reason_code, ocr_classification,
            field_agent_name, field_status, created_at, updated_at,
            CURRENT_DATE - bounce_date::date AS days_since_bounce
        FROM case_state
        ORDER BY loan_id, emi_due_date DESC NULLS LAST, created_at DESC
    ) latest
    ORDER BY updated_at DESC
"""


@router.get("/cases")
async def list_cases():
    pool = await get_pool()
    return [dict(r) for r in await pool.fetch(_LIST)]


@router.get("/cases/{loan_id}")
async def get_case(loan_id: str):
    pool = await get_pool()
    row = await pool.fetchrow(f"SELECT * FROM case_state WHERE id = {LATEST_CASE}", loan_id)
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")
    return {k: v for k, v in dict(row).items() if k != "supervisor_resume_token"}
