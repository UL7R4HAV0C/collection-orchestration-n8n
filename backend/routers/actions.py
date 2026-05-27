from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from n8n_client import call_n8n_webhook, post_n8n_webhook
from db import get_pool

router = APIRouter()


class ApproveFieldBody(BaseModel):
    supervisor: str = "Supervisor"


class SubmitEmandateBody(BaseModel):
    new_bank: str
    account_last4: str
    mandate_type: str
    tele_caller_name: str


class TriggerBounceBody(BaseModel):
    return_code: str = "INSUFFICIENT_FUNDS"


@router.post("/cases/{loan_id}/trigger-bounce")
async def trigger_bounce(loan_id: str, body: TriggerBounceBody):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT case_status, emi_amount FROM case_state WHERE loan_id = $1", loan_id
        )
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")
    if row["case_status"] != "PRE_DUE":
        raise HTTPException(
            status_code=400,
            detail=f"Case is '{row['case_status']}' — can only trigger bounce from PRE_DUE"
        )
    try:
        # Step 1: run bounce detection (marks BOUNCED, creates payment link, sends SMS)
        await post_n8n_webhook(
            "nach-bounce",
            {
                "loan_id": loan_id,
                "return_code": body.return_code,
                "amount": float(row["emi_amount"]),
            },
        )
        # Step 2: trigger orchestrator so it routes to voice bot
        result = await post_n8n_webhook(
            "orchestrator/nach-bounce",
            {"loan_id": loan_id},
        )
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/approve-field")
async def approve_field(loan_id: str, body: ApproveFieldBody):
    try:
        result = await call_n8n_webhook(
            "supervisor-approve",
            {"loan_id": loan_id, "supervisor": body.supervisor},
        )
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/submit-emandate")
async def submit_emandate(loan_id: str, body: SubmitEmandateBody):
    try:
        result = await call_n8n_webhook(
            "emandate-submitted",
            {
                "loan_id": loan_id,
                "new_bank": body.new_bank,
                "account_last4": body.account_last4,
                "mandate_type": body.mandate_type,
                "tele_caller_name": body.tele_caller_name,
            },
        )
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/trigger-next-cycle")
async def trigger_next_cycle(loan_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT case_status FROM case_state WHERE loan_id = $1", loan_id
        )
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")
    if row["case_status"] != "NEXT_CYCLE":
        raise HTTPException(
            status_code=400,
            detail=f"Case is '{row['case_status']}' — trigger-next-cycle only works for NEXT_CYCLE cases"
        )
    try:
        result = await post_n8n_webhook("trigger-next-cycle", {})
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
