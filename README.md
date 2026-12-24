# Collections Orchestration — n8n

An automated collections system for personal loans. When a customer's NACH (auto-debit) fails, this system detects the failure, discovers why it happened, recovers the current EMI payment, fixes the root cause so future EMIs succeed, and verifies the fix on the next billing cycle.

Built on **n8n 2.20.6** + **PostgreSQL 16**, running locally on Docker.

---

## Demo Scenario

**Prem Kumar** has a personal loan with a ₹12,400 monthly EMI. His NACH debit bounces because his HDFC bank account has been seized under a court order. The system runs a complete 18-day resolution cycle:

```
Bounce detected → Voice bot calls Prem → OCR confirms bank error →
Field agent collects cash → AI analysis decides rehab path →
Tele-caller re-registers NACH on ICICI account → Next cycle NACH succeeds → Case closed
```

---

## Architecture

### How it works

Every external event enters through a **checked webhook** of the workflow that handles it (the backend calls `nach-bounce`, `supervisor-approve`, `field-collected`, `emandate-submitted`, `trigger-next-cycle`, `nach-success` with the `x-internal-key` header; Twilio calls its callbacks with an `X-Twilio-Signature`; Razorpay's payment webhook is verified by fetching the payment link from Razorpay). Workflows start each other directly with Execute Workflow nodes. The **Orchestrator** has one job: after a bounce it waits for the payment window and starts the voice call only if the customer has not paid. Every update targets the newest `case_state` row of the loan and only from the statuses that may precede it, so a paid case stays paid. Every message and step is written to `case_events` for the dashboard.

```
Backend / Twilio / Razorpay  ->  checked webhook of one workflow
        ↓
Workflow does its step, updates case_state (parameterised SQL), logs case_events
        ↓
Starts the next workflow directly (Execute Workflow)
        ↓
PostgreSQL case_state (single source of truth)
```

### State machine

The `case_state` table tracks every case through 11 statuses:

```
PRE_DUE → BOUNCED → REASON_DISCOVERED → OCR_CONFIRMED →
FIELD_PENDING → FIELD_DISPATCHED → COLLECTED →
REHAB_ALLOCATED → NACH_REREGISTERED → NEXT_CYCLE → CLOSED
```

---

## Stack

| Layer | Technology |
|---|---|
| Workflow engine | n8n 2.20.6 (Docker, port 5679) |
| Database | PostgreSQL 16 (Docker, port 5433) |
| DB browser | pgAdmin 4.8.6 (Docker, port 5050) |
| SMS + Voice | Twilio Programmable Messaging + Voice |
| Speech-to-text | Sarvam AI Saaras v3 |
| OCR | AWS Rekognition DetectText (ap-south-1) |
| AI case analysis | AWS Bedrock — `global.anthropic.claude-sonnet-4-6` |
| Screenshot storage | AWS S3 (ap-south-1) |
| Payment links | Razorpay (test mode — real links) |
| Local tunnel | ngrok |

---

## Repository Structure

```
collection-orchestration-n8n/
│
├── n8n/
│   ├── workflows/              # All 11 workflow JSON files
│   │   ├── 00_orchestrator.json
│   │   ├── 01_wf_pre_due_sms.json
│   │   ├── 02_wf_pre_due_voice.json
│   │   ├── 03_wf_bounce_detection.json
│   │   ├── 04_wf_voice_bot_bounce.json
│   │   ├── 05_wf_ocr_screenshot.json
│   │   ├── 06_wf_field_recommend.json
│   │   ├── 07_wf_field_collection.json
│   │   ├── 08_wf_case_analysis.json
│   │   ├── 09_wf_tele_rehab.json
│   │   └── 10_wf_next_cycle_monitor.json
│   └── import.sh               # Upserts all workflows into n8n via API
│
├── postgres/
│   └── init/
│       ├── 01_case_state.sql   # Core 42-column state table
│       ├── 02_stub_tables.sql  # loan_accounts + field_agents (demo stubs)
│       ├── 03_seed.sql         # Prem Kumar + Ramesh seed data
│       └── 04_case_events_and_agent_phone.sql  # case_events log + field_agents.phone
│   └── migrations/             # the same changes for an existing database
│
├── lambda/
│   └── case_analysis/
│       ├── handler.py          # Lambda: routes case analysis + voice analysis to Bedrock
│       ├── config/
│       │   ├── iam/            # IAM trust + Bedrock+S3 invoke policies
│       │   └── prompts/        # case-analysis-prompt.json + voice-analysis-prompt.json
│       └── test_handler.py     # Unit tests (mock boto3)
│
├── scripts/
│   ├── setup_n8n.py            # Creates credentials + wires to workflow nodes
│   ├── setup_aws.py            # Creates S3 bucket + checks Bedrock access
│   ├── deploy_lambda.py        # One-shot: IAM + Lambda + API Gateway + Bedrock prompts
│   ├── check_lambda_logs.py    # Fetches recent CloudWatch logs for debugging
│   ├── fix_workflow_ids.py     # Updates Execute Workflow node IDs after re-import
│   ├── activate_workflows.py   # Publishes all workflows in dependency order
│   └── delete_all_workflows.py # Deletes all workflows (for clean re-import)
│
├── tests/e2e/                  # Isolated end-to-end suite (own Postgres + n8n + fake providers): tests/e2e/run.sh
│
├── docs/
│   ├── open-decisions.md       # 8 open technical decisions for collaborator review
│   ├── session-2026-05-14-e2e-setup.md  # Full E2E setup session log
│   └── superpowers/
│       ├── specs/              # Architecture design spec
│       └── plans/              # Infrastructure + workflows implementation plans
│
├── docker-compose.yml          # n8n + PostgreSQL + pgAdmin
├── .env.example                # Environment variable template
├── SETUP.md                    # Step-by-step setup guide (start here)
├── PREREQUISITE.md             # Business spec: 10 agents, 13 steps, 5 phases
└── todo.md                     # Project roadmap, current status, E2E test commands
```

---

## The 11 Workflows

### Orchestrator — Collections (`00_orchestrator.json`)

Two jobs, both small. It has no public webhooks other than the verified Razorpay endpoint.

1. **Payment window.** `wf_bounce_detection` starts it with the `loan_id` right after a bounce. It waits `PAYMENT_WAIT_SECONDS` (default 60), reads the newest case row, and stops if the case is already paid (`COLLECTED`, `REHAB_ALLOCATED`, `NACH_REREGISTERED`, `NEXT_CYCLE`, `CLOSED`). Otherwise it starts `wf_voice_bot_bounce`.
2. **Online payments.** `POST /webhook/razorpay-payment` does not trust the request body. It fetches the payment link from Razorpay with our keys and accepts only a link that is `paid` in the full amount; the case comes from the link's notes (`case_id`) or the stored `payment_link_id`. A bounce link paid on a case that is still open marks it `COLLECTED` (receipt `RPAY-...`) and starts `wf_case_analysis`. A link of an old EMI never settles a newer one. A bounce link paid on a case that was already paid (for example cash first) logs one "Another online payment received ... Check for a refund" event, once even if Razorpay sends the webhook again. A paid next-debit reminder link is logged for staff.

| `purpose` in the link notes | What a paid link does |
|---|---|
| `bounce` (default: bounce, alternate and dispatch links) | settles the open case, or is flagged as a double payment |
| `next_debit` (reminder link from `wf_next_cycle_monitor`) | logged: "Paid online through the reminder link ... Check this before the next debit" |

---

### wf_pre_due_sms (`01_wf_pre_due_sms.json`)

**Phase 1 — Pre-Due | Step 1 & 3**

Runs on a daily schedule. Queries `loan_accounts` for EMIs due in 10 days (Step 1) and 1 day (Step 3). Sends an SMS reminder via Twilio and upserts a `PRE_DUE` record in `case_state`.

The due date reaches the customer as text from the database (`to_char`, `days_until_due`), never as a JavaScript date, which would shift by a day in some time zones. A failed SMS is logged (`case_events`), not fatal.

**Key nodes:** `Daily EMI Check` → `Get Due Loans` → `Upsert Case State` → `Build SMS Text` → `Send SMS via Twilio` → `Log SMS Outcome`

---

### wf_pre_due_voice (`02_wf_pre_due_voice.json`)

**Phase 1 — Pre-Due | Step 2**

Runs on a daily schedule. Queries for EMIs due in 5 days and places an outbound Twilio voice call (a failed call is logged and does not stop the others). Serves TwiML (`/webhook/twiml/pre-due`) that plays the reminder once. A second TwiML endpoint, `/webhook/twiml/mandate-help`, serves the dashboard's Call Customer action: it dials `TELE_CALLER_PHONE` when set, otherwise plays a short message. Both endpoints check the `X-Twilio-Signature`.

**Key nodes:** `Daily T-5 Check` → `Get T-5 Loans` → `Place Pre-Due Call` → `Log Call Initiated` | `TwiML Pre-Due Script` → `Verify Pre-Due Signature` → `Return TwiML` | `TwiML Mandate Help` → `Build Mandate Help TwiML`

---

### wf_bounce_detection (`03_wf_bounce_detection.json`)

**Phase 2 — Bounce Response | Step 4**

`POST /webhook/nach-bounce` (header `x-internal-key`; JSON `loan_id`, `return_code`, optional `amount`). The backend makes this one call and the workflow does the rest:
- Wrong key: 401. Bad input: 400. A case that is not `PRE_DUE`: 409, no link, nothing changes.
- Otherwise marks the newest case row `BOUNCED` (`risk_priority = HIGH`, `delinquency_flag = true`) and **answers at once**.
- Creates a Razorpay payment link (reference = first 8 characters of the case id plus a timestamp, because Razorpay allows 40 characters; `expire_by` = 24 hours, stored as `payment_link_expiry`), sends it by SMS, saves it on the case, logs each step.
- Starts the Orchestrator itself (also when the link or the SMS failed: a Twilio or Razorpay failure never stops the case).

**Key nodes:** `NACH Bounce Webhook` → `Check Internal Key` → `Parse NACH Return` → `Mark Case BOUNCED` → `Respond Bounced` → `Create Payment Link` → `Send Bounce Alert SMS` → `Save Payment Link` → `Start Orchestrator`

---

### wf_voice_bot_bounce (`04_wf_voice_bot_bounce.json`)

**Phase 2 — Bounce Response | Step 5**

Started by the Orchestrator (with `loan_id`) or by the daily 09:00 schedule. Only a `BOUNCED` case with fewer than 3 calls is called. Every call is counted first (`voice_call_attempts`), then placed through the Twilio API with a status callback.

- **Call flow:** the TwiML (`/webhook/twiml/bounce-discovery`) asks the customer to speak after the beep and records. The recording callback (`/webhook/voice-outcome`) downloads the MP3 (only from `https://api.twilio.com`), transcribes it with Sarvam AI Saaras v3, sends the transcript to the Lambda for **Claude reason analysis**, and writes the reason (`CUSTOMER_STATED_ACCT_SEIZED`, `INSUFFICIENT_FUNDS`, `WRONG_ACCOUNT`, `UNKNOWN`) with confidence and explanation. Then it asks the customer for a screenshot on WhatsApp. A seized account is also sent an alternate payment link (24 hour expiry).
- **Call status** (`/webhook/twiml/call-status`, signed): no answer, busy or failed: wait `CALL_RETRY_MINUTES` (default 120) and call again, at most 3 calls, then the field recommendation. If the customer **answered** but no reason was recorded after the same wait (hung up before the beep, voicemail, the download or Sarvam failed), that counts as a wasted call and follows the same retry path; a failed download or transcription is logged (`case_events`, ok = false).
- **Daily safety net:** a case still `BOUNCED` with 3 calls and no change for a day (for example n8n was restarted during a wait) goes to the field recommendation.
- All callbacks check the `X-Twilio-Signature`. There is no "mock" recording bypass any more.

**Key nodes:** `Reserve Call Attempt` → `Place Bounce Discovery Call` | `Call Status Webhook` → `IF Customer Answered?` → `Wait for Recording` → `Read Attempts After Answer` | `Voice Outcome Webhook` → `Download Recording` → `Transcribe with Saaras v3` → `LLM Reason Analysis` → `Write Reason Code` → `Request OCR Screenshot`

---

### wf_ocr_screenshot (`05_wf_ocr_screenshot.json`)

**Phase 2 — Bounce Response | Step 6**

`POST /webhook/whatsapp-inbound` (Twilio, signed). Finds the sender's open bounced case (`BOUNCED` or `REASON_DISCOVERED`; the newest bounce if several match), confirms receipt on WhatsApp, downloads the image (only from `https://api.twilio.com`), uploads it to S3, runs AWS Rekognition `DetectText`, lets the AI classify bank and error, and writes the evidence (`OCR_CONFIRMED`), then starts the field recommendation.

- Low confidence (< 0.6): asks the customer for a clearer image.
- The AI service **failing** is not a blurry image: it is logged (`analysis`, ok = false, "Screenshot received but could not be analysed; staff should review it") and the customer is not asked again. The same event is logged when the download, S3 or Rekognition step fails.

**Key nodes:** `Extract Image URL` → `Find Case by Phone` → `Send Receipt Acknowledgment` → `Download Screenshot` → `Upload to S3` → `Run Rekognition OCR` → `Parse OCR Result` → `LLM OCR Analysis` → `Merge OCR Result` → `AI Failed?` → `Confidence Check` → `Write OCR Evidence`

> **Note:** AWS Textract `DetectDocumentText` is not available in `ap-south-1`. Replaced with
> Rekognition `DetectText` which is available and sufficient for reading bank error screenshots.

---

### wf_field_recommend (`06_wf_field_recommend.json`)

**Phase 3 — Field Resolution | Step 7**

Started when the OCR evidence is saved (or when the calls are used up). Picks an available agent from `field_agents` (the first free one by name; there is no distance calculation yet), builds a recommendation card, moves the case to `FIELD_PENDING` and texts the **supervisor** (`SUPERVISOR_PHONE`) a link to `DASHBOARD_URL/cases/{loan_id}/approve`. No number set: nothing is sent and the skip is logged. The message never goes to the customer.

The supervisor approves in the dashboard, whose backend calls `POST /webhook/supervisor-approve` (header `x-internal-key`; JSON `loan_id` and `supervisor`, the name stored with the approval; a missing or oversized name answers 400). It works only from `FIELD_PENDING` (otherwise 409) and moves the case to `FIELD_DISPATCHED`, then starts `wf_field_collection`.

**Human-in-the-loop:** the case waits in `FIELD_PENDING` until a supervisor approves. There is no waiting execution: the approval is a separate request.

**Key nodes:** `Get Case and Agent` → `Build Recommendation Card` → `Save Resume Token` → `Notify Supervisor` | `Supervisor Approve Webhook` → `Internal Key Valid?` → `Validate Approval` → `Mark Field Dispatched` → `Trigger Field Collection`

---

### wf_field_collection (`07_wf_field_collection.json`)

**Phase 3 — Field Resolution | Step 8**

Two parts.

1. **Dispatch** (started after approval, case `FIELD_DISPATCHED`): WhatsApps the dispatch details to the field agent (`field_agents.phone`, else `FIELD_AGENT_PHONE`; no number: skipped and logged, never sent to anyone else), creates a Razorpay payment link for the customer (short reference, loan id and case id in the notes) and tells the customer an agent is on the way. The "pay online" sentence is left out when no link could be created.
2. **Collection:** `POST /webhook/field-collected` (header `x-internal-key`; JSON `loan_id`, `amount`) marks the case `COLLECTED` with a unique receipt number `FLD-...`, only from `FIELD_DISPATCHED` (otherwise 409), sends the WhatsApp receipt to the customer and starts `wf_case_analysis`.

**Key nodes:** `Get Case Details` → `Build Dispatch Brief` → `Agent Phone Set?` → `WhatsApp to Field Agent` → `Create Dispatch Payment Link` → `Send Customer Dispatch WhatsApp` | `Field Collected Webhook` → `Mark COLLECTED` → `Send WhatsApp Receipt` → `Trigger Case Analysis`

---

### wf_case_analysis (`08_wf_case_analysis.json`)

**Phase 4 — NACH Rehab | Step 9**

Called by `wf_field_collection` after cash is collected. Reads the newest case row for the loan (only if it is `COLLECTED`), sends the case data to the **`case-analysis-bedrock` Lambda proxy** (`POST CASE_ANALYSIS_API_URL`, 30 second timeout) and saves the answer with a parameterised update that works only from `COLLECTED`. If the AI service fails or returns nothing, the case still moves to `REHAB_ALLOCATED` with `ai_resolution_path = 'MANUAL_REVIEW'` and a summary that says the AI was unavailable. The outcome is logged to `case_events` (kind `analysis`), then `wf_tele_rehab` is started.

**AI resolution paths:** `NACH_REREGISTER`, `LEGAL_ACTION`, `PAYMENT_PLAN`, `MANUAL_REVIEW`

**Lambda note:** n8n's HTTP Request node had a SigV4 service name bug for Bedrock. Replaced with a Lambda proxy (`case-analysis-bedrock`) behind API Gateway: n8n sends a plain HTTP POST with an API key, no AWS signing in n8n.

**Key nodes:** `Get Full Case Thread` → `Build Case Payload` → `Call Analysis Lambda` → `Prepare Resolution` → `Write Resolution Path` → `Case Updated?` → `Log Analysis Done` → `Trigger Tele Rehab`

---

### wf_tele_rehab (`09_wf_tele_rehab.json`)

**Phase 4 — NACH Rehab | Step 10**

Two entry points:
1. **Called by `wf_case_analysis`** → texts the brief to the tele-caller (`TELE_CALLER_PHONE`) with a link to the case in the dashboard. If that number is not set, nothing is sent and the skip is logged (`case_events`, ok = false). The message never goes to the customer.
2. **Webhook `POST /webhook/emandate-submitted`** (header `x-internal-key`; JSON `loan_id`, `bank`, `account_last4`, `mandate_type`, `tele_caller`). The values are stored exactly as sent. The case moves `REHAB_ALLOCATED` → `NACH_REREGISTERED`, `next_cycle_due_date` is set to one month after the EMI date (after a failed debit and a new mandate: one month after the date that failed), `next_cycle_nach_result` goes back to `PENDING`, and `wf_next_cycle_monitor` is started. Wrong key: 401. Bad input: 400. Case in any other status: 409, nothing changes.

**Human-in-the-loop:** the tele-caller calls the customer, helps with the e-mandate, then records it in the dashboard (which calls the webhook).

**Key nodes:** `Get Case and Brief` → `Build Tele Brief` → `Send Brief to Tele Team` | `Emandate Submitted Webhook` → `Check Key` → `Validate Mandate` → `Write New NACH Details` → `Trigger Next Cycle Monitor`

---

### wf_next_cycle_monitor (`10_wf_next_cycle_monitor.json`)

**Phase 5 — Next Cycle | Steps 11–13**

Four entry points:
1. **Called after `NACH_REREGISTERED`** → sets `case_status = NEXT_CYCLE`.
2. **Daily schedule (09:00)** → for every `NEXT_CYCLE` case whose `next_cycle_due_date` is tomorrow, creates a fallback Razorpay link and sends a WhatsApp reminder from `TWILIO_WHATSAPP_NUMBER`. Each case gets its own message. A missing number is skipped and logged.
3. **`POST /webhook/trigger-next-cycle`** with `{"loan_id": ...}` → sends that loan's reminder now (for demos). 409 if the case is not in `NEXT_CYCLE`.
4. **`POST /webhook/nach-success`** with `loan_id` and `status`. `SUCCESS` closes the case (`CLOSED`, risk back to `NORMAL`, delinquency cleared). Any other status records `FAILED` and returns the case to `REHAB_ALLOCATED`. Works only from `NEXT_CYCLE` or `NACH_REREGISTERED`.

Both webhooks need the `x-internal-key` header (`INTERNAL_WEBHOOK_KEY`); without it they answer 401 and change nothing.

**Key nodes:** `NACH Success Webhook` → `Check Key` → `Parse NACH Result` → `Apply Debit Result` | `Daily Next Cycle Check` → `Get Next Cycle Cases` → `Create Fallback Payment Link` → `Build Reminder` → `Send Next Cycle WhatsApp`

---

## Database Schema

### `case_state` (core table)

42 columns tracking the full lifecycle of every case. Key column groups:

| Group | Columns | Written by |
|---|---|---|
| Identity | `loan_id`, `customer_name`, `customer_phone`, `emi_amount` | `wf_pre_due_sms` |
| Phase | `case_status`, `current_phase` | All workflows |
| Bounce | `nach_return_code`, `bounce_date`, `risk_priority`, `delinquency_flag` | `wf_bounce_detection` |
| Reason | `reason_code`, `voice_call_summary`, `payment_link_url` | `wf_voice_bot_bounce` |
| OCR | `ocr_extracted_text`, `ocr_bank_detected`, `ocr_confidence`, `ocr_screenshot_s3_url` | `wf_ocr_screenshot` |
| Field | `field_agent_name`, `supervisor_approved_at`, `field_status`, `field_receipt_number` | `wf_field_recommend`, `wf_field_collection` |
| Rehab | `ai_resolution_path`, `ai_case_summary`, `new_nach_bank`, `new_nach_account_last4` | `wf_case_analysis`, `wf_tele_rehab` |
| Next cycle | `next_cycle_nach_result`, `case_closed_at` | `wf_next_cycle_monitor` |

### Stub tables (demo only)

- **`loan_accounts`** — replaces CRM/loan DB. Seeded with Prem Kumar (`LOAN-PK-2024-001`, EMI ₹12,400).
- **`field_agents`** — replaces field agent app backend. Seeded with Ramesh (2.3 km away).

---

## The 4 Agentic Patterns

This system demonstrates four agentic design patterns:

| Pattern | Where used |
|---|---|
| **Multi-agent coordination** | Bounce event triggers Risk + Engagement + Sentinel in parallel |
| **Human-in-the-loop** | Supervisor approves field dispatch; tele-caller handles NACH re-registration |
| **Tool use & APIs** | Every workflow calls real external services (Twilio, AWS, Sarvam AI) |
| **Parallel execution** | Bounce detection fans out to multiple agents simultaneously |

---

## 5 Design Principles

1. **Never assume the bounce reason** — treat `RTRN-005` as unknown, discover via voice bot
2. **Verbal → structured → verified** — customer's spoken reason becomes a reason code, then OCR confirms it before any costly action
3. **Cheap before expensive** — SMS → voice → payment link → field agent (escalate only when evidence justifies it)
4. **Human-in-the-loop at irreversible decisions** — AI never auto-dispatches or auto-decides rehab paths
5. **Immediate recovery ≠ case closed** — getting the ₹12,400 cash is not the end; the NACH must be re-registered or the bounce repeats next month

---

## Quick Start

See **[SETUP.md](SETUP.md)** for the complete setup guide.

**Returning session (already set up):**

```bash
# Git Bash — window 1: start services
docker compose up -d

# Git Bash — window 2: start tunnel (keep open)
ngrok http 5679
```

Put the new URL in `.env` and recreate the containers that read it:

```
python scripts/update_ngrok_url.py https://<your-ngrok-url>
docker compose up -d n8n backend
```

**Trigger the demo:** open the dashboard (http://localhost:5173) and use the case actions. Behind the buttons the backend calls the n8n webhooks with the `x-internal-key` header; you do not need curl.

---

## Open Decisions

8 technical decisions pending collaborator input — see **[docs/open-decisions.md](docs/open-decisions.md)**:

| # | Issue | Status |
|---|---|---|
| 1 | Bedrock SigV4 signing | ✅ Fixed — Lambda proxy (`case-analysis-bedrock`), no SigV4 in n8n |
| 2 | n8n Wait node bug | Workaround — two-execution handoff |
| 3 | Razorpay payment links | ✅ Fixed — real Razorpay links in all 3 workflows |
| 4 | Field agent app backend | Stub — no backend yet |
| 5 | Workflow auto-chaining | ✅ Fixed — every step starts the next one directly (bounce→orchestrator→voice, OCR→field, collection→analysis→tele→next cycle) |
| 6 | Textract vs Rekognition | ✅ Fixed — using Rekognition |
| 7 | ngrok URL management | Workaround — `python scripts/update_ngrok_url.py <url>` updates `.env`, then `docker compose up -d n8n backend` |
| 8 | Sarvam AI live test | ✅ Fixed — E2E verified with real call + S3 recording |

---

## Known Limitations (Demo Build)

| Issue | Production Fix |
|---|---|
| SQL built by text interpolation | Fixed in the 2026-12 workflow repair: every Postgres node uses `$1, $2` parameters (see `docs/superpowers/specs/2026-12-23-workflow-repair-design.md`) |
| `loan_accounts` / `field_agents` are stub tables | Replace with CRM / field app APIs |
| Distance calculation hardcoded at 2.3 km | Google Maps / AWS Location Distance Matrix API |
| Only one bounce reason handled (`RTRN-005` account seizure) | Add reason-code branching for `RTRN-001`, `RTRN-003`, `RTRN-007` |
| ngrok URL changes on every restart | Deploy n8n on EC2/ECS with real domain |
| No retry logic on failed API calls | Add error handling nodes + exponential backoff |
| `wf_next_cycle_monitor` used only the first loan when several were in NEXT_CYCLE | Fixed: each case gets its own link and message |

---

## Key Files Reference

| File | Purpose |
|---|---|
| `SETUP.md` | Step-by-step setup guide — start here |
| `PREREQUISITE.md` | Business spec: 10 agents, 13 steps, 5 phases, design principles |
| `todo.md` | Project roadmap and status (parts are historical, see the note at its top) |
| `docs/open-decisions.md` | Technical decisions pending review |
| `docs/session-2026-05-14-e2e-setup.md` | Full log of the E2E setup session — every bug hit and fixed |
| `.env.example` | All required environment variables with descriptions |
| `prem-kumar-seized-account.html` | Interactive 13-step demo storyboard — open in browser |
