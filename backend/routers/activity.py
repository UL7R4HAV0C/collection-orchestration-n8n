from fastapi import APIRouter
from db import get_pool

router = APIRouter()


def _derive_events(row: dict) -> list[dict]:
    loan_id = row["loan_id"]
    events = []

    def add(label: str, ts):
        if ts:
            events.append({"loan_id": loan_id, "event": label, "timestamp": str(ts)})

    add("Case created", row.get("created_at"))
    add("NACH bounced", row.get("bounce_date"))
    if row.get("reason_code"):
        add("Voice call — reason discovered", row.get("bounce_date") or row.get("created_at"))
    if row.get("ocr_confidence"):
        add(f"OCR confirmed — {row.get('ocr_bank_detected', 'bank')} {int((row['ocr_confidence'] or 0) * 100)}%",
            row.get("supervisor_approved_at") or row.get("updated_at"))
    add("Supervisor approved", row.get("supervisor_approved_at"))
    if row.get("field_receipt_number"):
        add(f"Cash collected — receipt {row['field_receipt_number']}", row.get("field_collected_at") or row.get("supervisor_approved_at"))
    if row.get("ai_resolution_path"):
        add(f"AI analysis — {row['ai_resolution_path']}", row.get("case_closed_at") or row.get("updated_at"))
    if row.get("new_nach_bank"):
        add(f"E-mandate submitted — {row['new_nach_bank']} ****{row.get('new_nach_account_last4', '')}", row.get("updated_at"))
    add("Case closed", row.get("case_closed_at"))

    return events


@router.get("/activity")
async def get_activity():
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM case_state ORDER BY updated_at DESC LIMIT 100"
    )

    all_events = []
    for row in rows:
        all_events.extend(_derive_events(dict(row)))

    all_events = [e for e in all_events if e["timestamp"]]
    all_events.sort(key=lambda e: e["timestamp"], reverse=True)
    return all_events[:200]
