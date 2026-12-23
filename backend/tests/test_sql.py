"""Runs the real list, case and activity SQL on temporary tables that hide the real ones for one connection."""
import asyncio
import os
from unittest.mock import AsyncMock, patch

import asyncpg
import pytest

from routers.activity import get_activity
from routers.cases import get_case, list_cases

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs Postgres")


async def _scenario():
    conn = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        await conn.execute("""
            CREATE TEMP TABLE case_state (LIKE public.case_state INCLUDING DEFAULTS);
            CREATE TEMP TABLE case_events (
                id serial, loan_id text, kind text, detail text, ok boolean, created_at timestamptz DEFAULT now());
            INSERT INTO case_state (loan_id, customer_name, emi_due_date, case_status, bounce_date, created_at) VALUES
                ('L1', 'Asha', '2026-04-05', 'CLOSED', '2026-04-06', '2026-04-01'),
                ('L1', 'Asha', '2026-05-05', 'BOUNCED', '2026-05-06', '2026-05-01'),
                ('L2', 'Ravi', '2026-05-05', 'PRE_DUE', NULL, '2026-05-01');
            INSERT INTO case_events (loan_id, kind, detail, ok, created_at)
                VALUES ('L1', 'sms', 'Payment link could not be sent', false, '2026-05-07');
        """)
        with patch("routers.cases.get_pool", AsyncMock(return_value=conn)), \
             patch("routers.activity.get_pool", AsyncMock(return_value=conn)):
            return await list_cases(), await get_case("L1"), await get_activity("L1"), await get_activity(None)
    finally:
        await conn.close()


def test_newest_cycle_and_activity_feed():
    cases, case, one, everything = asyncio.run(_scenario())
    assert {(c["loan_id"], c["case_status"]) for c in cases} == {("L1", "BOUNCED"), ("L2", "PRE_DUE")}
    assert case["case_status"] == "BOUNCED" and "supervisor_resume_token" not in case
    assert (one[0]["event"], one[0]["ok"], one[0]["customer_name"]) == ("Payment link could not be sent", False, "Asha")
    assert [e["event"] for e in one].count("Payment bounced") == 2
    assert {e["loan_id"] for e in one} == {"L1"} and {e["loan_id"] for e in everything} == {"L1", "L2"}
    assert [e["timestamp"] for e in one] == sorted((e["timestamp"] for e in one), reverse=True)
