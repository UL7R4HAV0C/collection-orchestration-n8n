from fastapi import APIRouter

from db import get_pool

router = APIRouter()

# Milestones that carry their own timestamp, plus everything the workflows logged.
_FEED = """
    WITH feed AS (
        SELECT loan_id, 'case' AS kind, 'Case opened' AS event, true AS ok, created_at AS timestamp FROM case_state
        UNION ALL
        SELECT loan_id, 'bounce', 'Payment bounced', true, bounce_date FROM case_state
        UNION ALL
        SELECT loan_id, 'field', 'Field visit approved by ' || COALESCE(supervisor_approved_by, 'a supervisor'),
               true, supervisor_approved_at FROM case_state
        UNION ALL
        SELECT loan_id, 'payment', 'Payment received, receipt ' || COALESCE(field_receipt_number, 'not recorded'),
               true, field_collected_at FROM case_state
        UNION ALL
        SELECT loan_id, 'case', 'Case closed', true, case_closed_at FROM case_state
        UNION ALL
        SELECT loan_id, kind, detail, ok, created_at FROM case_events
    )
    SELECT feed.*, (
        SELECT customer_name FROM case_state c WHERE c.loan_id = feed.loan_id
        ORDER BY emi_due_date DESC NULLS LAST LIMIT 1
    ) AS customer_name
    FROM feed
    WHERE timestamp IS NOT NULL AND ($1::text IS NULL OR loan_id = $1)
    ORDER BY timestamp DESC
    LIMIT 200
"""


@router.get("/activity")
async def get_activity(loan_id: str | None = None):
    pool = await get_pool()
    return [dict(r) for r in await pool.fetch(_FEED, loan_id)]
