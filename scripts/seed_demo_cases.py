"""
Seed demo cases into case_state (and loan_accounts) for the dashboard demo.

Each case gets its own dummy phone number (+9100000000xx), so no case shares a
number with another and none is a real person. Replace them in the database
if you want a real phone to receive messages.

The database password comes from the environment, never from this file:
    set -a; . ./.env; set +a          (Git Bash / WSL)
    python scripts/seed_demo_cases.py

Inserts 8 cases spread across all pipeline stages. A loan that already has a
case is skipped, so running it twice does not duplicate anything.
Pass --reset to delete the seeded loans first and insert them again.

Optional environment: POSTGRES_USER (default n8n), POSTGRES_HOST (localhost),
POSTGRES_PORT (5433, the port docker-compose publishes).
"""

import os
import sys
import argparse
import psycopg2
from datetime import datetime, timedelta, timezone



def db_settings():
    password = os.environ.get("POSTGRES_PASSWORD")
    if not password:
        print("POSTGRES_PASSWORD is not set in the environment.")
        print("Load it from .env first:  set -a; . ./.env; set +a")
        sys.exit(1)
    return {
        "host": os.environ.get("POSTGRES_HOST", "localhost"),
        "port": int(os.environ.get("POSTGRES_PORT", "5433")),
        "dbname": "n8n",
        "user": os.environ.get("POSTGRES_USER", "n8n"),
        "password": password,
    }


def phone_for(index):
    """Dummy number, one per demo case: +910000000020, +910000000021, ..."""
    return f"+9100000000{20 + index:02d}"


NOW = datetime.now(timezone.utc)

# 8 demo cases — one per interesting pipeline stage
CASES = [
    # --- BOUNCED (fresh, high risk) ---
    {
        "loan_id": "LOAN-AR-2024-002",
        "customer_name": "Anita Rao",
        "emi_amount": 18500,
        "emi_due_date": (NOW - timedelta(days=3)).date(),
        "case_status": "BOUNCED",
        "risk_priority": "HIGH",
        "nach_return_code": "INSUFFICIENT_FUNDS",
        "bounce_date": NOW - timedelta(days=3),
        "nach_bank": "ICICI",
        "nach_account_last4": "7823",
    },
    # --- REASON_DISCOVERED ---
    {
        "loan_id": "LOAN-MS-2024-003",
        "customer_name": "Mahesh Sharma",
        "emi_amount": 8750,
        "emi_due_date": (NOW - timedelta(days=5)).date(),
        "case_status": "REASON_DISCOVERED",
        "risk_priority": "NORMAL",
        "nach_return_code": "ACCOUNT_FROZEN",
        "bounce_date": NOW - timedelta(days=5),
        "reason_code": "ACCOUNT_FROZEN",
        "voice_call_summary": "Customer confirmed account frozen due to court order",
        "voice_reason_confidence": "0.91",
        "nach_bank": "SBI",
        "nach_account_last4": "4512",
    },
    # --- OCR_CONFIRMED ---
    {
        "loan_id": "LOAN-DP-2024-004",
        "customer_name": "Deepa Pillai",
        "emi_amount": 22000,
        "emi_due_date": (NOW - timedelta(days=7)).date(),
        "case_status": "OCR_CONFIRMED",
        "risk_priority": "HIGH",
        "nach_return_code": "ACCOUNT_CLOSED",
        "bounce_date": NOW - timedelta(days=7),
        "reason_code": "ACCOUNT_CLOSED",
        "voice_call_summary": "Customer opened new account at Axis Bank",
        "voice_reason_confidence": "0.87",
        "ocr_bank_detected": "SBI",
        "ocr_classification": "Account closure notice",
        "ocr_confidence": 0.93,
        "nach_bank": "SBI",
        "nach_account_last4": "9012",
    },
    # --- FIELD_PENDING (needs supervisor approval) ---
    {
        "loan_id": "LOAN-RK-2024-005",
        "customer_name": "Rajan Krishnan",
        "emi_amount": 15200,
        "emi_due_date": (NOW - timedelta(days=9)).date(),
        "case_status": "FIELD_PENDING",
        "risk_priority": "HIGH",
        "nach_return_code": "TECHNICAL_DECLINE",
        "bounce_date": NOW - timedelta(days=9),
        "reason_code": "LOST_JOB",
        "voice_call_summary": "Customer lost job, willing to pay via cash collection",
        "voice_reason_confidence": "0.89",
        "field_agent_name": "Suresh Babu",
        "field_agent_distance_km": 4.2,
        "nach_bank": "HDFC",
        "nach_account_last4": "3344",
    },
    # --- FIELD_DISPATCHED ---
    {
        "loan_id": "LOAN-NM-2024-006",
        "customer_name": "Nalini Mehta",
        "emi_amount": 9800,
        "emi_due_date": (NOW - timedelta(days=12)).date(),
        "case_status": "FIELD_DISPATCHED",
        "risk_priority": "NORMAL",
        "nach_return_code": "INSUFFICIENT_FUNDS",
        "bounce_date": NOW - timedelta(days=12),
        "reason_code": "SALARY_DELAY",
        "voice_call_summary": "Salary delayed, cash ready at home",
        "voice_reason_confidence": "0.94",
        "field_agent_name": "Prakash Nair",
        "field_agent_distance_km": 2.8,
        "supervisor_approved_by": "Vikram",
        "supervisor_approved_at": NOW - timedelta(days=1),
        "field_status": "DISPATCHED",
        "nach_bank": "Axis",
        "nach_account_last4": "6677",
    },
    # --- REHAB_ALLOCATED (AI analysis done) ---
    {
        "loan_id": "LOAN-ST-2024-007",
        "customer_name": "Sunil Thakur",
        "emi_amount": 31000,
        "emi_due_date": (NOW - timedelta(days=14)).date(),
        "case_status": "REHAB_ALLOCATED",
        "risk_priority": "HIGH",
        "nach_return_code": "ACCOUNT_FROZEN",
        "bounce_date": NOW - timedelta(days=14),
        "reason_code": "ACCOUNT_FROZEN",
        "voice_call_summary": "Account frozen, wants to register NACH on new Kotak account",
        "voice_reason_confidence": "0.96",
        "ocr_bank_detected": "HDFC",
        "ocr_classification": "Legal freeze notice",
        "ocr_confidence": 0.95,
        "field_agent_name": "Amit Verma",
        "field_agent_distance_km": 6.1,
        "supervisor_approved_by": "Vikram",
        "supervisor_approved_at": NOW - timedelta(days=4),
        "field_status": "DISPATCHED",
        "field_collected_at": NOW - timedelta(days=3),
        "field_receipt_number": "RCP-2024-007",
        "ai_resolution_path": "NACH_REREGISTRATION",
        "ai_case_summary": "Account frozen due to legal order. Cash collected. Customer ready to register new NACH on Kotak account. Recommend tele-caller follow-up for e-mandate.",
        "nach_bank": "HDFC",
        "nach_account_last4": "8899",
    },
    # --- NEXT_CYCLE ---
    {
        "loan_id": "LOAN-BG-2024-008",
        "customer_name": "Bhavna Gupta",
        "emi_amount": 13600,
        "emi_due_date": (NOW - timedelta(days=18)).date(),
        "case_status": "NEXT_CYCLE",
        "risk_priority": "NORMAL",
        "nach_return_code": "INSUFFICIENT_FUNDS",
        "bounce_date": NOW - timedelta(days=18),
        "reason_code": "SALARY_DELAY",
        "voice_call_summary": "Temporary cash flow issue, registered new NACH",
        "voice_reason_confidence": "0.92",
        "field_agent_name": "Ramesh Yadav",
        "field_agent_distance_km": 3.5,
        "supervisor_approved_by": "Vikram",
        "supervisor_approved_at": NOW - timedelta(days=10),
        "field_collected_at": NOW - timedelta(days=9),
        "field_receipt_number": "RCP-2024-008",
        "ai_resolution_path": "NACH_REREGISTRATION",
        "ai_case_summary": "Salary delay caused bounce. Cash collected. New NACH registered on SBI account.",
        "tele_caller_name": "Anjali",
        "new_nach_bank": "SBI",
        "new_nach_account_last4": "1122",
        "new_nach_mandate_type": "E-mandate (net banking)",
        "next_cycle_due_date": (NOW + timedelta(days=5)).date(),
        "nach_bank": "ICICI",
        "nach_account_last4": "5566",
    },
    # --- PRE_DUE (fresh, upcoming EMI) ---
    {
        "loan_id": "LOAN-VJ-2024-009",
        "customer_name": "Vijay Joshi",
        "emi_amount": 6400,
        "emi_due_date": (NOW + timedelta(days=8)).date(),
        "case_status": "PRE_DUE",
        "risk_priority": "NORMAL",
        "nach_bank": "Kotak",
        "nach_account_last4": "2233",
    },
]

STATUS_PHASE = {
    "PRE_DUE": 1, "BOUNCED": 2, "REASON_DISCOVERED": 2, "OCR_CONFIRMED": 2,
    "FIELD_PENDING": 3, "FIELD_DISPATCHED": 3, "COLLECTED": 3,
    "REHAB_ALLOCATED": 4, "NACH_REREGISTERED": 4,
    "NEXT_CYCLE": 5, "CLOSED": 5,
}

SEEDED_IDS = [c["loan_id"] for c in CASES]


def seed(conn):
    cur = conn.cursor()
    inserted = 0

    skipped = 0

    for index, c in enumerate(CASES):
        loan_id = c["loan_id"]
        phone = phone_for(index)

        # One case per loan: due dates are relative to today, so the unique
        # (loan_id, emi_due_date) index would not stop a second run from duplicating.
        cur.execute("SELECT 1 FROM case_state WHERE loan_id = %s", (loan_id,))
        if cur.fetchone():
            skipped += 1
            print(f"  - {loan_id}  already has a case, skipped")
            continue

        # loan_accounts row
        cur.execute("""
            INSERT INTO loan_accounts (loan_id, customer_name, customer_phone, customer_whatsapp,
                emi_amount, emi_due_date, nach_bank, nach_account_last4)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (loan_id) DO NOTHING
        """, (
            loan_id, c["customer_name"], phone, phone,
            c["emi_amount"], c["emi_due_date"],
            c.get("nach_bank", "HDFC"), c.get("nach_account_last4", "0000"),
        ))

        # case_state row
        cur.execute("""
            INSERT INTO case_state (
                loan_id, customer_name, customer_phone, customer_whatsapp,
                emi_amount, emi_due_date, case_status, current_phase, risk_priority,
                nach_return_code, bounce_date,
                reason_code, voice_call_summary, voice_reason_confidence,
                ocr_bank_detected, ocr_classification, ocr_confidence,
                field_agent_name, field_agent_distance_km,
                supervisor_approved_by, supervisor_approved_at,
                field_status, field_collected_at, field_receipt_number,
                ai_resolution_path, ai_case_summary,
                tele_caller_name, new_nach_bank, new_nach_account_last4, new_nach_mandate_type,
                next_cycle_due_date
            ) VALUES (
                %s,%s,%s,%s,%s,%s,%s,%s,%s,
                %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s
            )
            ON CONFLICT (loan_id, emi_due_date) DO NOTHING
        """, (
            loan_id, c["customer_name"], phone, phone,
            c["emi_amount"], c["emi_due_date"],
            c["case_status"], STATUS_PHASE.get(c["case_status"], 1),
            c.get("risk_priority", "NORMAL"),
            c.get("nach_return_code"),  c.get("bounce_date"),
            c.get("reason_code"),       c.get("voice_call_summary"),
            c.get("voice_reason_confidence"),
            c.get("ocr_bank_detected"), c.get("ocr_classification"),
            c.get("ocr_confidence"),
            c.get("field_agent_name"),  c.get("field_agent_distance_km"),
            c.get("supervisor_approved_by"), c.get("supervisor_approved_at"),
            c.get("field_status", "PENDING"), c.get("field_collected_at"),
            c.get("field_receipt_number"),
            c.get("ai_resolution_path"), c.get("ai_case_summary"),
            c.get("tele_caller_name"),  c.get("new_nach_bank"),
            c.get("new_nach_account_last4"), c.get("new_nach_mandate_type"),
            c.get("next_cycle_due_date"),
        ))
        inserted += 1
        print(f"  ✓ {loan_id}  {c['customer_name']:<20}  {c['case_status']}")

    conn.commit()
    cur.close()
    print(f"\nInserted {inserted} cases, skipped {skipped} that already existed.")


def reset(conn):
    cur = conn.cursor()
    cur.execute("SELECT to_regclass('case_events')")
    if cur.fetchone()[0]:
        cur.execute("DELETE FROM case_events WHERE loan_id = ANY(%s)", (SEEDED_IDS,))
    cur.execute("DELETE FROM case_state WHERE loan_id = ANY(%s)", (SEEDED_IDS,))
    cur.execute("DELETE FROM loan_accounts WHERE loan_id = ANY(%s)", (SEEDED_IDS,))
    conn.commit()
    cur.close()
    print(f"Deleted seeded cases: {SEEDED_IDS}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="Delete seeded cases first")
    args = parser.parse_args()

    try:
        conn = psycopg2.connect(**db_settings())
    except Exception as e:
        print(f"DB connection failed: {e}")
        print("Make sure Docker is running and postgres is on port 5433.")
        sys.exit(1)

    if args.reset:
        reset(conn)

    print("Seeding demo cases...")
    seed(conn)
    conn.close()
