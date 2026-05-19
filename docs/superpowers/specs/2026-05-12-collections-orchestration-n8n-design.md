# Collections Orchestration — n8n Design Spec
**Date:** 2026-05-12
**Status:** Approved for implementation planning

---

## Context

A lender runs automated collections for personal loans. When a customer's NACH (auto-debit EMI) fails, the system must detect the failure, discover the true reason, recover the current EMI, fix the root cause, and verify the fix on the next cycle.

This spec covers the full n8n implementation of that flow, based on the Prem Kumar storyboard (`prem-kumar-seized-account.html`) and the ground-truth reference (`PREREQUISITE.md`). The build starts as a working demo (some external systems stubbed) with a clear path to production.

---

## 1. Infrastructure — Docker Setup

### Services (`docker-compose.yml`)
```
n8n          → port 5678   (workflow engine)
postgres     → port 5432   (n8n DB + case_state + demo stubs)
pgadmin      → port 5050   (optional, DB inspection during demo)
```

### Why PostgreSQL (not SQLite)
SQLite locks under concurrent sub-workflow executions. PostgreSQL handles parallel writes cleanly and is production-ready from day one.

### Key n8n Environment Variables
| Variable | Value | Purpose |
|---|---|---|
| `DB_TYPE` | `postgresdb` | Use Postgres instead of SQLite |
| `N8N_ENCRYPTION_KEY` | `<random string>` | Encrypts stored credentials |
| `WEBHOOK_URL` | ngrok public URL (demo) / real domain (prod) | Base URL for Wait node resume links |
| `EXECUTIONS_PROCESS` | `main` | Single process, simpler for local |

### Local Start Command (WSL)
```
docker compose up -d
```
Then open `http://localhost:5678`.

### ngrok (demo only)
Required so external services (Sarvam AI callback, WhatsApp inbound, supervisor approval) can reach `localhost:5678`.
```
ngrok http 5678
```
Set the generated HTTPS URL as `WEBHOOK_URL`. **Production replacement:** deploy n8n on EC2/ECS behind a real domain — ngrok is removed entirely.

---

## 2. Credentials (stored in n8n credential store — never hardcoded)

| Service | Credential type | Used by |
|---|---|---|
| AWS (Access Key + Secret) | AWS credential | Textract (OCR), Bedrock (AI), S3 (screenshot storage) |
| Twilio | Account SID + Auth Token | SMS, WhatsApp |
| Sarvam AI | API key | Voice bot outbound calls + callbacks |
| Razorpay | Key ID + Key Secret | Payment link generation |
| PostgreSQL | Connection string | case_state reads/writes across all workflows |

> **SWAPPABLE NOTE:** Sarvam AI API key and vendor are subject to change. Every Sarvam AI HTTP Request node is tagged `# SWAPPABLE: voice bot vendor (currently Sarvam AI)` in its n8n description field.

---

## 3. Workflow Architecture

### Approach: Option B — 10 sub-workflows + 1 Orchestrator

The **Orchestrator** is the single entry point for all events. It reads `case_status` from Postgres and uses a Switch node to route to the correct sub-workflow. It never calls external APIs directly.

### Orchestrator Triggers
| Trigger type | Event | Routes to |
|---|---|---|
| Schedule | T-10, T-1 before EMI due | `wf_pre_due_sms` |
| Schedule | T-5 before EMI due | `wf_pre_due_voice` |
| Schedule | T+1 morning after bounce | `wf_voice_bot_bounce` |
| Webhook | NACH return from bank | `wf_bounce_detection` |
| Webhook | WhatsApp inbound image | `wf_ocr_screenshot` |
| Webhook | Sarvam AI call outcome | Routes based on `case_status` |
| Wait node resume | Supervisor approval (resumes `wf_field_recommend` directly — Orchestrator not involved) | `wf_field_recommend` continues → calls `wf_field_collection` |
| Webhook | Field agent "collected" callback | Continues `wf_field_collection` |
| Webhook | NACH success (next cycle) | `wf_next_cycle_monitor` |
| Schedule | Next cycle pre-due | `wf_next_cycle_monitor` |

### The 10 Sub-workflows

| # | Workflow ID | Phase | Trigger | Agents embodied | Patterns |
|---|---|---|---|---|---|
| 1 | `wf_pre_due_sms` | Pre-Due | Schedule (T-10, T-1) | Engagement | Tool use |
| 2 | `wf_pre_due_voice` | Pre-Due | Schedule (T-5) | Voice Bot | Tool use |
| 3 | `wf_bounce_detection` | Bounce Response | Webhook (NACH return) | Sentinel, Risk, Engagement | Multi-agent, Parallel, Tool use |
| 4 | `wf_voice_bot_bounce` | Bounce Response | Schedule (T+1 AM) | Voice Bot, Payment | Multi-agent, Tool use |
| 5 | `wf_ocr_screenshot` | Bounce Response | Webhook (WhatsApp image) | Vision | Tool use |
| 6 | `wf_field_recommend` | Field Resolution | Called by Orchestrator after OCR confirms | Field Ops, Voice Bot | Multi-agent, Human-in-loop, Tool use |
| 7 | `wf_field_collection` | Field Resolution | Called by `wf_field_recommend` after Wait node resumes | Field Ops, Engagement | Human-in-loop, Tool use |
| 8 | `wf_case_analysis` | NACH Rehab | Called by Orchestrator after COLLECTED | AI Case Analysis | Multi-agent, Tool use |
| 9 | `wf_tele_rehab` | NACH Rehab | Called by Orchestrator after case_analysis | Tele Support, Engagement | Human-in-loop, Tool use |
| 10 | `wf_next_cycle_monitor` | Next Cycle | Schedule + Webhook (NACH success) | Voice Bot, Engagement, Sentinel, Risk | Tool use, Parallel |

### Parallel Execution in `wf_bounce_detection` (Step 4)
```
Webhook receives NACH return
  → Parse loan_id + return_code
  → Split node (parallel)
      Branch A: Postgres UPDATE risk_priority = HIGH   [Risk Intelligence inline]
      Branch B: Twilio SMS (bounce alert + Razorpay payment link)   [Engagement + Payment inline]
      Branch C: Write case_state: status = BOUNCED, nach_return_code   [Sentinel logging]
  → Merge node
  → Write updated_at
```

### Human-in-the-Loop in `wf_field_recommend` (Step 7)
```
Build recommendation card (field agent, distance, slot, OCR summary)
  → Write supervisor_resume_token to case_state
  → Send card to supervisor (n8n built-in form URL)
  → Wait node (pauses workflow — no dispatch yet)
  [Supervisor opens URL, reviews card, clicks Approve]
  → Wait node resumes → case_status = FIELD_DISPATCHED
  → wf_field_recommend calls wf_field_collection via Execute Workflow node
```

---

## 4. Data Model

### Table: `case_state`
Central state store. All sub-workflows read/write via Postgres nodes.

```sql
-- IDENTITY
id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
loan_id                 VARCHAR NOT NULL,
customer_name           VARCHAR,
customer_phone          VARCHAR,
customer_whatsapp       VARCHAR,
emi_amount              NUMERIC(12,2),
emi_due_date            DATE,

-- PHASE TRACKING
case_status             VARCHAR NOT NULL DEFAULT 'PRE_DUE',
current_phase           INT DEFAULT 1,
created_at              TIMESTAMPTZ DEFAULT now(),
updated_at              TIMESTAMPTZ DEFAULT now(),

-- BOUNCE DATA (wf_bounce_detection)
nach_return_code        VARCHAR,
bounce_date             TIMESTAMPTZ,
risk_priority           VARCHAR DEFAULT 'NORMAL',
delinquency_flag        BOOLEAN DEFAULT FALSE,

-- REASON DISCOVERY (wf_voice_bot_bounce)
reason_code             VARCHAR,
voice_call_summary      TEXT,
payment_link_url        VARCHAR,
payment_link_expiry     TIMESTAMPTZ,

-- OCR EVIDENCE (wf_ocr_screenshot)
ocr_extracted_text      TEXT,
ocr_bank_detected       VARCHAR,
ocr_classification      VARCHAR,
ocr_confidence          FLOAT,
ocr_screenshot_s3_url   VARCHAR,

-- FIELD RESOLUTION (wf_field_recommend + wf_field_collection)
field_agent_name        VARCHAR,
field_agent_distance_km FLOAT,
field_slot_time         TIMESTAMPTZ,
supervisor_approved_by  VARCHAR,
supervisor_approved_at  TIMESTAMPTZ,
supervisor_resume_token VARCHAR,
field_status            VARCHAR DEFAULT 'PENDING',
field_collected_at      TIMESTAMPTZ,
field_receipt_number    VARCHAR,

-- NACH REHAB (wf_case_analysis + wf_tele_rehab)
ai_resolution_path      VARCHAR,
ai_case_summary         TEXT,
tele_caller_name        VARCHAR,
new_nach_bank           VARCHAR,
new_nach_account_last4  VARCHAR,
new_nach_mandate_type   VARCHAR,
new_nach_status         VARCHAR,

-- NEXT CYCLE (wf_next_cycle_monitor)
next_cycle_due_date     DATE,
next_cycle_commitment   VARCHAR,
next_cycle_nach_result  VARCHAR DEFAULT 'PENDING',
case_closed_at          TIMESTAMPTZ
```

### `case_status` State Machine
```
PRE_DUE → BOUNCED → REASON_DISCOVERED → OCR_CONFIRMED
  → FIELD_PENDING → FIELD_DISPATCHED → COLLECTED
  → REHAB_ALLOCATED → NACH_REREGISTERED
  → NEXT_CYCLE → CLOSED
```

### Demo Stub Tables
> **These are placeholders. Mark all reads from these tables in n8n node descriptions as `# STUB: replace with [system] API`. Schema will change significantly when real systems are connected.**

```sql
-- STUB: replace with real loan DB / CRM API
loan_accounts (
  loan_id, customer_name, customer_phone, customer_whatsapp,
  emi_amount, emi_due_date, nach_bank, nach_account_last4
)

-- STUB: replace with field agent mobile app backend API
field_agents (
  agent_id, name, lat, lng, available BOOLEAN, current_case_id UUID
)
```

**Stub dependency map:**
| Stub | Read by | Production replacement |
|---|---|---|
| `loan_accounts` | `wf_pre_due_sms`, `wf_pre_due_voice`, `wf_bounce_detection`, `wf_next_cycle_monitor` | Loan DB / CRM API |
| `field_agents` | `wf_field_recommend`, `wf_field_collection` | Field agent app backend API |
| `field_agent_distance_km` (computed manually) | `wf_field_recommend` | Google Maps / AWS Location Distance Matrix API |

---

## 5. External Service Wiring

| Service | Provider | n8n node type | Used by workflows | Swappable? |
|---|---|---|---|---|
| SMS | Twilio | HTTP Request / Twilio node | wf_pre_due_sms, wf_bounce_detection, wf_voice_bot_bounce | No (but vendor can change) |
| WhatsApp | Twilio WhatsApp | HTTP Request | wf_field_collection, wf_next_cycle_monitor | No |
| Voice bot | **Sarvam AI** | HTTP Request | wf_pre_due_voice, wf_voice_bot_bounce, wf_next_cycle_monitor | **YES — tag all nodes** |
| OCR | AWS Textract | HTTP Request (AWS sig v4) | wf_ocr_screenshot | No |
| Screenshot storage | AWS S3 | HTTP Request | wf_ocr_screenshot | No |
| AI case analysis | AWS Bedrock (Claude) | HTTP Request (AWS sig v4) | wf_case_analysis | No |
| Payment links | Razorpay | HTTP Request | wf_voice_bot_bounce, wf_next_cycle_monitor | No |
| Supervisor approval | n8n built-in form | Wait node + Form node | wf_field_recommend, wf_field_collection | No |

### AWS Bedrock Note
Model: `anthropic.claude-3-5-sonnet-20241022-v2:0` (or latest in account's enabled region).
Use `AWS_DEFAULT_REGION` env var (not `AWS_REGION` — reserved in Lambda environments).

---

## 6. Design Principles (from spec — must be preserved in every workflow)

1. **Never assume the bounce reason** — `wf_bounce_detection` writes `reason_unknown` until voice bot updates it
2. **Verbal → structured → verified** — reason_code written in Step 5, OCR confirms in Step 6, field dispatch only after OCR confidence ≥ 0.85
3. **Cheap before expensive** — SMS → voice → payment link → field. No field dispatch without OCR confirmation
4. **Human-in-the-loop at irreversible decisions** — Wait node blocks field dispatch; tele-caller handles NACH re-registration
5. **Immediate recovery ≠ case closed** — `case_status = COLLECTED` does not close the case; NACH rehab phase must complete
6. **Verify the fix** — `wf_next_cycle_monitor` exists solely to confirm rehab worked; NACH success closes the case
7. **Parallelism on trigger events** — Split node in `wf_bounce_detection`; parallel branches in `wf_next_cycle_monitor` (success path)
8. **Tone shifts with context** — Different SMS/WhatsApp templates per phase (pre-due neutral, post-bounce empathetic, next-cycle acknowledging)

---

## 7. Verification Plan (how to test end-to-end)

1. `docker compose up -d` — n8n + Postgres running
2. `ngrok http 5678` — public webhook URL active
3. Seed `loan_accounts` with Prem Kumar's loan record and `field_agents` with Ramesh
4. Trigger `wf_pre_due_sms` manually → verify Twilio SMS received on Prem's number
5. Trigger `wf_bounce_detection` with mock NACH webhook payload → verify risk_priority = HIGH in Postgres + bounce SMS received
6. Trigger `wf_voice_bot_bounce` → Sarvam AI places call → verify reason_code written to case_state
7. Send test WhatsApp image → verify `wf_ocr_screenshot` writes OCR fields to case_state
8. Verify `wf_field_recommend` generates supervisor form URL + Wait node active
9. Open supervisor form URL → click Approve → verify `wf_field_collection` resumes + WhatsApp receipt sent
10. Trigger `wf_case_analysis` → verify Bedrock returns resolution_path + tele brief written
11. Trigger `wf_tele_rehab` → verify new_nach_status = SUBMITTED
12. Trigger `wf_next_cycle_monitor` with NACH success payload → verify case_status = CLOSED + delinquency_flag = FALSE

---

## 8. What Is Not In Scope (this build)

- Multiple bounce reason branches (only account seizure path is fully built)
- DND / RBI fair-practice compliance rules
- Retry logic for failed API calls (handled in Phase 2)
- Multi-tenant / multi-lender support
- Production deployment (EC2, ECS, load balancer)
