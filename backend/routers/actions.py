import os
import re
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field, StringConstraints

from auth import User, allow, from_dashboard
from db import LATEST_CASE, get_pool
from n8n_client import WorkflowError, call_workflow


router = APIRouter(dependencies=[Depends(from_dashboard)])

# Workflows receive these values too, so SQL syntax is refused here as well. Names may hold an apostrophe.
SafeText = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\w[\w .'’\-]{0,59}$")]
SAFE_CODE = r"^[A-Za-z0-9_\-]{1,60}$"
LoanId = Annotated[str, Path(pattern=SAFE_CODE)]
MandateType = Literal[
    "E-mandate (net banking)", "E-mandate (debit card)", "Physical NACH", "UPI Autopay"
]


# Who may do what. The person's name is taken from the login, never from the request.
Supervisor = Annotated[User, allow("supervisor")]
TeleCaller = Annotated[User, allow("tele_caller")]
Either = Annotated[User, allow("supervisor", "tele_caller")]


class HoldFieldBody(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class SubmitEmandateBody(BaseModel):
    new_bank: SafeText
    account_last4: str = Field(pattern=r"^[0-9]{4}$")
    mandate_type: MandateType


class TriggerBounceBody(BaseModel):
    return_code: str = Field("INSUFFICIENT_FUNDS", pattern=SAFE_CODE)


MOVED_ON = "This case has already moved on. Refresh to see where it is now."


async def _case_in(loan_id: str, *allowed: str) -> dict:
    """The newest case row for a loan, if its status allows the action."""
    pool = await get_pool()
    row = await pool.fetchrow(
        f"SELECT id, case_status, emi_amount, customer_phone FROM case_state WHERE id = {LATEST_CASE}",
        loan_id,
    )
    if not row:
        raise HTTPException(404, "Case not found")
    if row["case_status"] not in allowed:
        raise HTTPException(409, MOVED_ON)
    return dict(row)


async def _run(path: str, body: dict) -> dict:
    try:
        return {"success": True, "result": await call_workflow(path, body)}
    except httpx.TimeoutException:
        raise HTTPException(
            504, "The workflow is taking longer than usual. Check the case before trying again."
        )
    except WorkflowError as e:
        raise HTTPException(502, str(e))
    except httpx.ConnectError:
        raise HTTPException(502, "The workflow server could not be reached, so nothing was changed.")
    except httpx.HTTPError:
        raise HTTPException(502, "The connection to the workflow server broke. Check the case before trying again.")


@router.post("/cases/{loan_id}/trigger-bounce")
async def trigger_bounce(loan_id: LoanId, body: TriggerBounceBody, user: Supervisor):
    case = await _case_in(loan_id, "PRE_DUE")
    return await _run("nach-bounce", {
        "loan_id": loan_id,
        "return_code": body.return_code,
        "amount": float(case["emi_amount"] or 0),
    })


@router.post("/cases/{loan_id}/approve-field")
async def approve_field(loan_id: LoanId, user: Supervisor):
    await _case_in(loan_id, "FIELD_PENDING")
    return await _run("supervisor-approve", {"loan_id": loan_id, "supervisor": user.name})


@router.post("/cases/{loan_id}/hold-field")
async def hold_field(loan_id: LoanId, body: HoldFieldBody, user: Supervisor):
    """Keep the agent back. The case stays FIELD_PENDING and can still be approved later."""
    case = await _case_in(loan_id, "FIELD_PENDING")
    pool = await get_pool()
    async with pool.acquire() as conn, conn.transaction():
        # An approval can land after the check above, and then the agent is already on the way.
        held = await conn.fetchval(
            "UPDATE case_state SET field_status = 'ON_HOLD' "
            "WHERE id = $1 AND case_status = 'FIELD_PENDING' RETURNING id",
            case["id"],
        )
        if not held:
            raise HTTPException(409, MOVED_ON)
        await conn.execute(
            "INSERT INTO case_events (loan_id, kind, detail, ok) VALUES ($1, 'field', $2, true)",
            loan_id, f"Visit put on hold by {user.name}: {body.reason}",
        )
    return {"success": True}


@router.post("/cases/{loan_id}/record-collection")
async def record_collection(loan_id: LoanId, user: Supervisor):
    """The agent has the cash: issues the receipt, messages the customer, starts case analysis."""
    await _case_in(loan_id, "FIELD_DISPATCHED")
    return await _run("field-collected", {"loan_id": loan_id})


@router.post("/cases/{loan_id}/submit-emandate")
async def submit_emandate(loan_id: LoanId, body: SubmitEmandateBody, user: TeleCaller):
    await _case_in(loan_id, "REHAB_ALLOCATED")
    return await _run("emandate-submitted", {
        "loan_id": loan_id,
        "bank": body.new_bank,
        "account_last4": body.account_last4,
        "mandate_type": body.mandate_type,
        "tele_caller": user.name,
    })


@router.post("/cases/{loan_id}/trigger-next-cycle")
async def trigger_next_cycle(loan_id: LoanId, user: Either):
    """Send this customer the reminder for the next debit."""
    await _case_in(loan_id, "NEXT_CYCLE")
    return await _run("trigger-next-cycle", {"loan_id": loan_id})


class RecordDebitBody(BaseModel):
    cleared: bool


@router.post("/cases/{loan_id}/record-debit")
async def record_debit(loan_id: LoanId, body: RecordDebitBody, user: Either):
    """Cleared closes the case. Failed sends it back for another mandate."""
    case = await _case_in(loan_id, "NEXT_CYCLE", "NACH_REREGISTERED")
    return await _run("nach-success", {
        "loan_id": loan_id,
        "status": "SUCCESS" if body.cleared else "FAILED",
        "amount": float(case["emi_amount"] or 0),
    })


INDIA = timezone(timedelta(hours=5, minutes=30))


def _india_hour() -> int:
    return datetime.now(INDIA).hour


def _check_calling_hours() -> None:
    """The same rule as the voice workflow: "from-to" in India time, 8-19 if unset or unreadable."""
    start, end = 8, 19
    match = re.fullmatch(r"(\d{1,2})-(\d{1,2})", os.environ.get("CALLING_HOURS", "").strip())
    if match and int(match[1]) < int(match[2]) <= 24:
        start, end = int(match[1]), int(match[2])
    if not start <= _india_hour() < end:
        raise HTTPException(409, f"Customers can only be called between {start}:00 and {end}:00, India time.")


@router.post("/cases/{loan_id}/call-customer")
async def call_customer(loan_id: LoanId, user: TeleCaller):
    case = await _case_in(loan_id, "REHAB_ALLOCATED")
    _check_calling_hours()
    sid, token, sender, public_url = (
        os.environ.get(name, "")
        for name in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER", "WEBHOOK_URL")
    )
    if not all([sid, token, sender, public_url]):
        raise HTTPException(503, "Calling is not set up on the server. Add the Twilio settings to .env.")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
                auth=(sid, token),
                data={
                    "To": case["customer_phone"],
                    "From": sender,
                    "Url": f"{public_url.rstrip('/')}/webhook/twiml/mandate-help",
                },
            )
    except (httpx.ConnectError, httpx.ConnectTimeout):
        raise HTTPException(502, "The phone service could not be reached, so no call was made.")
    except httpx.HTTPError:
        raise HTTPException(504, "The phone service did not confirm the call. It may still ring, so wait before trying again.")
    if r.is_error:
        # Twilio's reply can hold account details, so it stays in the server log.
        print(f"[call-customer] Twilio error {r.status_code} for {loan_id}: {r.text}")
        raise HTTPException(502, "The phone service refused the call. The server log has the reason.")
    return {"success": True, "status": r.json().get("status")}
