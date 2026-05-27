# Logical Gaps Fixes — Design Spec
**Date:** 2026-05-27
**Scope:** Fix all 9 logical gaps identified in the 2026-05-26 gaps audit (todo.md). Grouped by file for minimal re-imports.

---

## Overview

Nine gaps found during live E2E demo. Four are critical (break or mislead demo), five are important (degrade demo quality). All fixes applied by editing n8n workflow JSON files directly and re-importing, plus DB migrations, a backend endpoint, frontend change, and one new script.

**Approach:** File order (Approach B) — group changes that touch the same file, commit after each group.

---

## DB Migrations (prerequisite)

Two new columns added to `case_state`:

| Column | Type | Default | Purpose |
|---|---|---|---|
| `payment_link_id` | `varchar(100)` | `NULL` | Razorpay `plink_xxx` ID — used to match Razorpay webhook to a case |
| `voice_call_attempts` | `int` | `0` | Tracks voice call retry count for no-answer escalation |

**Files:**
- `postgres/migrations/001_add_payment_link_id.sql` — `ALTER TABLE case_state ADD COLUMN IF NOT EXISTS payment_link_id varchar(100);`
- `postgres/migrations/002_add_voice_call_attempts.sql` — `ALTER TABLE case_state ADD COLUMN IF NOT EXISTS voice_call_attempts int DEFAULT 0;`
- `postgres/init/01_case_state.sql` — add both columns so fresh installs include them

**Run once manually:**
```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -f /docker-entrypoint-initdb.d/migrations/001_add_payment_link_id.sql
docker compose exec postgres psql -U n8n -d n8n -f /docker-entrypoint-initdb.d/migrations/002_add_voice_call_attempts.sql
```
Or run the SQL directly:
```bash
docker compose exec postgres psql -U n8n -d n8n -c "ALTER TABLE case_state ADD COLUMN IF NOT EXISTS payment_link_id varchar(100); ALTER TABLE case_state ADD COLUMN IF NOT EXISTS voice_call_attempts int DEFAULT 0;"
```

---

## Group 1 — `00_orchestrator.json` (Gaps 1 + 2)

### Gap 1 — Timing: voice bot fires before payment window

**Problem:** Orchestrator triggers voice bot immediately after bounce detection. Customer who pays via Razorpay link within minutes still gets a call.

**Fix — node additions to the nach-bounce path:**

```
nach-bounce webhook
  → wf_bounce_detection (existing)
  → Wait 30 min                          [NEW: Wait node]
  → Get case_status from DB              [NEW: Postgres SELECT]
  → IF case_status = 'COLLECTED'?        [NEW: IF node]
      YES → call wf_case_analysis        [NEW: Execute Workflow node]
      NO  → call wf_voice_bot_bounce     [existing Execute Workflow node]
```

Wait node: 30 minutes (`resumeAmount: 30`, `resumeUnit: minutes`).
IF condition: `{{ $json.case_status === 'COLLECTED' }}`.

### Gap 2 — Razorpay payment webhook missing

**Problem:** Razorpay fires `payment_link.paid` but n8n has no listener. System never detects digital payments.

**Fix — new webhook path in orchestrator:**

```
POST /webhook/razorpay-payment            [NEW: Webhook node]
  → Extract loan_id from reference_id    [NEW: Set node]
  → Mark case COLLECTED                  [NEW: Postgres UPDATE]
  → call wf_case_analysis                [NEW: Execute Workflow node]
```

`reference_id` format: `LOAN-PK-2024-001-1716800000000`
Extract loan_id: `{{ $json.body.payload.payment_link.entity.reference_id.replace(/-\d+$/, '') }}`

Postgres UPDATE:
```sql
UPDATE case_state
SET case_status = 'COLLECTED', updated_at = NOW()
WHERE loan_id = '{{ $json.loan_id }}'
```

**Razorpay dashboard config (manual step):**
Settings → Webhooks → Add URL: `{WEBHOOK_URL}/webhook/razorpay-payment`, event: `payment_link.paid`

---

## Group 2 — `03_wf_bounce_detection.json` (Gap 3)

### Gap 3 — payment_link_id not saved; silent failure on link creation

**Problem:** `Create Payment Link` has `continueOnFail: true` — 8 of 11 cases silently miss the link. `payment_link_id` never stored so Razorpay webhook can't match back to a case.

**Fix — restructure nodes after Create Payment Link:**

```
Create Payment Link (existing, keep continueOnFail: true)
  → IF short_url exists?                 [NEW: IF node]
      YES → Save Payment Link + ID       [MODIFIED: Postgres UPDATE — add payment_link_id]
          → Send Bounce Alert SMS        [existing]
      NO  → Log Link Creation Failure    [NEW: Set node — sets error_note field]
          → Send Bounce Alert SMS        [existing — still send SMS, just without link]
```

IF condition: `{{ $json.short_url !== undefined && $json.short_url !== '' }}`

Postgres UPDATE (save both fields):
```sql
UPDATE case_state
SET payment_link_url = '{{ $json.short_url }}',
    payment_link_id  = '{{ $json.id }}',
    updated_at = NOW()
WHERE loan_id = '{{ $json.loan_id }}'
```

The `id` field in Razorpay's payment link response is the `plink_xxx` identifier used in webhook matching.

---

## Group 3 — `07_wf_field_collection.json` (Gaps 4 + 5)

### Gap 5 — Push to Field Agent App hits fake URL

**Problem:** HTTP Request to `http://field-agent-app-backend/api/dispatch` always fails. `continueOnFail` hides it.

**Fix:** Replace the fake HTTP Request node with a **WhatsApp message to field agent**:
- To: `REPLACE_WITH_FIELD_AGENT_PHONE` (same placeholder pattern as other workflows)
- Message: `"Dispatch: {{ $json.customer_name }}, collect ₹{{ $json.emi_amount }}. Phone: {{ $json.customer_phone }}. Reason: account seized."`
- Uses existing Twilio WhatsApp credential

### Gap 4 — No digital payment option when field agent dispatched

**Problem:** Customer only gets an agent visit notice. No Razorpay link, no UPI option.

**Fix — add after field agent WhatsApp:**

```
WhatsApp to field agent (Gap 5 fix above)
  → Create Razorpay Payment Link         [NEW: HTTP Request node]
  → Send WhatsApp to customer            [NEW: Twilio WhatsApp node]
```

Razorpay payload: same pattern as `wf_bounce_detection`, `reference_id = loan_id + '-' + Date.now()`.

WhatsApp message to customer:
`"Our agent {{ $json.field_agent_name }} is on the way. You can also pay ₹{{ $json.emi_amount }} online before they arrive: {{ $json.short_url }}"`

Node order in workflow:
1. Get Case Details (existing)
2. Build Dispatch Brief (existing)
3. WhatsApp to field agent (Gap 5 — replaces fake HTTP Request)
4. Create Razorpay link (Gap 4 — new)
5. WhatsApp to customer with link (Gap 4 — new)
6. Generate Receipt (existing)
7. Mark COLLECTED (existing)
8. Send WhatsApp Receipt (existing)
9. Trigger Case Analysis (existing)

---

## Group 4 — `04_wf_voice_bot_bounce.json` (Gap 6)

### Gap 6 — No retry if customer doesn't answer

**Problem:** If customer doesn't pick up, case stays at `BOUNCED` forever. No retry, no escalation path.

**Fix — add after Place Bounce Discovery Call:**

```
Place Bounce Discovery Call (existing)
  → IF call status = no-answer or busy?  [NEW: IF node]
      NO (answered) → existing flow continues
      YES →
        Increment voice_call_attempts    [NEW: Postgres UPDATE]
        → IF attempts < 3?              [NEW: IF node]
            YES → Wait 2h               [NEW: Wait node]
                → Place Bounce Discovery Call (loop back)
            NO  → Call wf_field_recommend directly  [NEW: Execute Workflow node]
```

IF condition (no-answer check): `{{ ['no-answer', 'busy', 'failed'].includes($json.status) }}`

Postgres UPDATE (increment):
```sql
UPDATE case_state
SET voice_call_attempts = COALESCE(voice_call_attempts, 0) + 1,
    updated_at = NOW()
WHERE loan_id = '{{ $json.loan_id }}'
RETURNING voice_call_attempts
```

IF condition (attempts check): `{{ $json.voice_call_attempts < 3 }}`

Wait node: 2 hours (`resumeAmount: 2`, `resumeUnit: hours`).

Escalation path calls `wf_field_recommend` via Execute Workflow node with `{"loan_id": "{{ $json.loan_id }}"}`.

---

## Group 5 — `10_wf_next_cycle_monitor.json` (Gap 7)

### Gap 7 — Next cycle monitor can't be triggered manually

**Problem:** Workflow only runs at 8 AM daily. Demo cases in `NEXT_CYCLE` can't be advanced without waiting until morning.

**Fix — add Execute Workflow Trigger as third entry point:**

Add an **Execute Workflow Trigger** node alongside the existing Schedule Trigger and NACH Success Webhook nodes. This makes the workflow callable from other workflows or the frontend.

No changes to core logic — the trigger just feeds into the existing `Get Next Cycle Cases` Postgres query.

**Frontend** (`frontend/src/pages/CaseDetail.tsx` or Dashboard):
- Show **"Trigger NACH Check"** button when `case_status === 'NEXT_CYCLE'`
- On click: call existing `POST /api/cases/{loan_id}/execute` backend endpoint (already implemented)
- Button label: `"Trigger NACH Check"`, shows spinner while pending

---

## Group 6 — Backend + Frontend (Gap 8)

### Gap 8 — Tele-caller has no outbound call, only a form

**Problem:** Tele-caller submits e-mandate but never calls the customer first. Real flow: tele-caller calls customer to confirm bank details, then submits.

**Backend — new endpoint:**

File: `backend/routers/actions.py` (add to existing actions router)

```
POST /api/cases/{loan_id}/call-customer
```

Logic:
1. Query `case_state` for `customer_phone`
2. POST to `https://api.twilio.com/2010-04-01/Accounts/{SID}/Calls.json`
   - `To`: customer_phone
   - `From`: `TWILIO_PHONE_NUMBER` env var
   - `Url`: `{WEBHOOK_URL}/webhook/twiml/pre-due` (reuse existing TwiML — or a new tele-caller TwiML endpoint)
3. Return `{"call_sid": "...", "status": "initiated"}`

Env vars used: `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` (already in `.env`).

**Frontend** (`frontend/src/pages/TeleCaller.tsx`):
- Add **"Call Customer"** button above the e-mandate submission form
- On click: `POST /api/cases/{loan_id}/call-customer`
- States: idle → loading (spinner) → success (`"Call initiated ✓"`) → error (inline message)
- Button disabled while loading or after success

---

## Group 7 — `scripts/update_ngrok_url.py` (Gap 9)

### Gap 9 — ngrok URL must be updated in 3 places on every restart

**Problem:** Each ngrok restart requires manual updates to n8n Variables, Twilio sandbox config, and Razorpay webhook URL. Easy to miss one and break the demo.

**New script:** `scripts/update_ngrok_url.py`

```
Usage: python scripts/update_ngrok_url.py https://<new-ngrok-url>
```

Steps:
1. Validate the URL (must start with `https://`)
2. Update n8n `WEBHOOK_URL` variable via n8n API (`PATCH /api/v1/variables/{id}`)
   - Falls back to direct Postgres UPDATE on `variables` table if API returns 403 (community edition), same pattern as `setup_n8n.py`
3. Print: `"✓ n8n WEBHOOK_URL updated"`
4. Print: `"\n📱 Manual: Update Twilio sandbox inbound URL to:\n   {url}/webhook/whatsapp-inbound"`
5. Print: `"\n💳 Manual: Update Razorpay webhook URL to:\n   {url}/webhook/razorpay-payment"`

Env vars used: `N8N_API_KEY` (or falls back to `POSTGRES_*` vars), same as `setup_n8n.py`.

---

## Summary of All File Changes

| File | Gaps fixed | Type |
|---|---|---|
| `postgres/init/01_case_state.sql` | 3, 6 | DB schema |
| `postgres/migrations/001_add_payment_link_id.sql` | 3 | New file |
| `postgres/migrations/002_add_voice_call_attempts.sql` | 6 | New file |
| `n8n/workflows/00_orchestrator.json` | 1, 2 | Workflow edit |
| `n8n/workflows/03_wf_bounce_detection.json` | 3 | Workflow edit |
| `n8n/workflows/07_wf_field_collection.json` | 4, 5 | Workflow edit |
| `n8n/workflows/04_wf_voice_bot_bounce.json` | 6 | Workflow edit |
| `n8n/workflows/10_wf_next_cycle_monitor.json` | 7 | Workflow edit |
| `backend/routers/actions.py` | 8 | Backend edit |
| `frontend/src/pages/TeleCaller.tsx` | 8 | Frontend edit |
| `frontend/src/pages/CaseDetail.tsx` (or Dashboard) | 7 | Frontend edit |
| `scripts/update_ngrok_url.py` | 9 | New file |

---

## Testing Each Fix

| Gap | Test |
|---|---|
| 1 | Trigger nach-bounce → wait 30 min (or mock via short wait) → verify voice bot not called if case is COLLECTED |
| 2 | Send mock Razorpay webhook to `/webhook/razorpay-payment` → verify case_status = COLLECTED, wf_case_analysis triggered |
| 3 | Trigger nach-bounce → check case_state for both payment_link_url and payment_link_id populated |
| 4 | Trigger field collection → verify customer receives WhatsApp with Razorpay link |
| 5 | Trigger field collection → verify field agent receives WhatsApp dispatch message (no HTTP error) |
| 6 | Mock no-answer call status → verify voice_call_attempts increments, retry fires after 2h |
| 7 | Click "Trigger NACH Check" button on dashboard → verify workflow runs immediately |
| 8 | Click "Call Customer" on TeleCaller page → verify Twilio call placed to customer |
| 9 | Run `python scripts/update_ngrok_url.py https://test.ngrok.io` → verify n8n variable updated, manual steps printed |
