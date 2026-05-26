from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from n8n_client import call_n8n_webhook

router = APIRouter()


class ApproveFieldBody(BaseModel):
    supervisor: str = "Supervisor"


class SubmitEmandateBody(BaseModel):
    new_bank: str
    account_last4: str
    mandate_type: str
    tele_caller_name: str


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
