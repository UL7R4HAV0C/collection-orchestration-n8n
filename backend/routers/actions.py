import os
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, Field
from n8n_client import WorkflowError, call_n8n_webhook, post_n8n_webhook
from db import get_pool

router = APIRouter()

# The workflows paste these values into SQL text, so quotes and other syntax must not reach them.
SAFE_TEXT = r"^[\w .\-]{1,60}$"
SAFE_CODE = r"^[A-Za-z0-9_\-]{1,60}$"
LoanId = Annotated[str, Path(pattern=SAFE_CODE)]
MandateType = Literal[
    "E-mandate (net banking)", "E-mandate (debit card)", "Physical NACH", "UPI Autopay"
]


async def _require_status(loan_id: str, allowed: tuple[str, ...], action: str):
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT case_status, emi_amount FROM case_state WHERE loan_id = $1", loan_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")
    if row["case_status"] not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Case is '{row['case_status']}'. You can {action} only from {' or '.join(allowed)}.",
        )
    return row


class ApproveFieldBody(BaseModel):
    supervisor: str = Field("Supervisor", pattern=SAFE_TEXT)


class SubmitEmandateBody(BaseModel):
    new_bank: str = Field(pattern=SAFE_TEXT)
    account_last4: str = Field(pattern=r"^[0-9]{4}$")
    mandate_type: MandateType
    tele_caller_name: str = Field(pattern=SAFE_TEXT)


class TriggerBounceBody(BaseModel):
    return_code: str = Field("INSUFFICIENT_FUNDS", pattern=SAFE_CODE)


@router.post("/cases/{loan_id}/trigger-bounce")
async def trigger_bounce(loan_id: LoanId, body: TriggerBounceBody):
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
        bounce_error = None
        try:
            await post_n8n_webhook(
                "nach-bounce",
                {
                    "loan_id": loan_id,
                    "return_code": body.return_code,
                    "amount": float(row["emi_amount"]),
                },
            )
        except WorkflowError as e:
            bounce_error = e  # the case may already be BOUNCED, so still route it onwards
        # Step 2: trigger orchestrator so it routes to voice bot
        result = await post_n8n_webhook(
            "orchestrator/nach-bounce",
            {"loan_id": loan_id},
        )
        if bounce_error:
            raise bounce_error
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/approve-field")
async def approve_field(loan_id: LoanId, body: ApproveFieldBody):
    try:
        result = await call_n8n_webhook(
            "supervisor-approve",
            {"loan_id": loan_id, "supervisor": body.supervisor},
        )
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/submit-emandate")
async def submit_emandate(loan_id: LoanId, body: SubmitEmandateBody):
    try:
        result = await call_n8n_webhook(
            "emandate-submitted",
            {
                "loan_id": loan_id,
                "bank": body.new_bank,  # names workflow 09 reads
                "account_last4": body.account_last4,
                "mandate_type": body.mandate_type,
                "tele_caller": body.tele_caller_name,
            },
        )
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/record-collection")
async def record_collection(loan_id: LoanId):
    """Field agent has the cash: issues the receipt, messages the customer, starts case analysis."""
    await _require_status(loan_id, ("FIELD_DISPATCHED",), "record a collection")
    try:
        result = await call_n8n_webhook("field-collected", {"loan_id": loan_id})
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/record-debit")
async def record_debit(loan_id: LoanId):
    """The next instalment cleared on the new mandate: closes the case."""
    row = await _require_status(loan_id, ("NEXT_CYCLE", "NACH_REREGISTERED"), "record a cleared debit")
    try:
        result = await post_n8n_webhook(
            "nach-success",
            {"loan_id": loan_id, "status": "SUCCESS", "amount": float(row["emi_amount"] or 0)},
        )
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/cases/{loan_id}/trigger-next-cycle")
async def trigger_next_cycle(loan_id: LoanId):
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


@router.post("/cases/{loan_id}/call-customer")
async def call_customer(loan_id: LoanId):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT customer_phone, case_status FROM case_state WHERE loan_id = $1", loan_id
        )
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")
    # Gate on case status — tele-caller calls are only valid during NACH rehab
    if row["case_status"] != "REHAB_ALLOCATED":
        raise HTTPException(
            status_code=400,
            detail=f"Case is '{row['case_status']}' — call-customer only valid for REHAB_ALLOCATED cases"
        )

    account_sid = os.environ.get("TWILIO_ACCOUNT_SID", "")
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN", "")
    from_number = os.environ.get("TWILIO_PHONE_NUMBER", "")
    webhook_url = os.environ.get("WEBHOOK_URL", "")

    if not all([account_sid, auth_token, from_number, webhook_url]):
        raise HTTPException(status_code=500, detail="Twilio env vars not configured in backend")

    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Calls.json",
            auth=(account_sid, auth_token),
            data={
                "To": row["customer_phone"],
                "From": from_number,
                "Url": f"{webhook_url}/webhook/twiml/pre-due",
            },
        )

    if r.status_code not in (200, 201):
        # Log full Twilio error server-side; return generic message to client
        print(f"[call-customer] Twilio error {r.status_code} for {loan_id}: {r.text}")
        raise HTTPException(status_code=502, detail="Failed to initiate call")

    call_data = r.json()
    return {"call_sid": call_data["sid"], "status": call_data["status"], "to": row["customer_phone"]}
