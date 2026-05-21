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

Every external event (NACH bounce, voice recording, WhatsApp screenshot, NACH success) hits a webhook on the **Orchestrator**. The Orchestrator reads the current `case_status` from PostgreSQL and routes to the appropriate sub-workflow via a Switch node. Sub-workflows run their logic, update `case_state`, and return. The Orchestrator never does business logic itself — it only routes.

```
External Event (webhook / schedule)
        ↓
Orchestrator — reads case_status → Switch
        ↓
Sub-workflow (does the work, updates DB)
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
│       └── 03_seed.sql         # Prem Kumar + Ramesh seed data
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

The central router. Receives all inbound events and dispatches to sub-workflows based on `case_status`.

**Webhooks it listens on:**
| Path | Triggered by | Routes to |
|---|---|---|
| `POST /webhook/nach-bounce` | Bank/processor NACH return | `wf_bounce_detection` |
| `POST /webhook/voice-outcome` | Twilio recording callback | `wf_voice_bot_bounce` |
| `POST /webhook/whatsapp-inbound` | Twilio WhatsApp inbound | `wf_ocr_screenshot` |
| `POST /webhook/nach-success` | Bank/processor NACH success | `wf_next_cycle_monitor` |

**Switch routing:**
| `case_status` | Calls |
|---|---|
| `BOUNCED` | `wf_voice_bot_bounce` |
| `REASON_DISCOVERED` | `wf_ocr_screenshot` |
| `OCR_CONFIRMED` | `wf_field_recommend` |
| `COLLECTED` | `wf_case_analysis` |
| `REHAB_ALLOCATED` | `wf_tele_rehab` |
| `NACH_REREGISTERED` | `wf_next_cycle_monitor` |

---

### wf_pre_due_sms (`01_wf_pre_due_sms.json`)

**Phase 1 — Pre-Due | Step 1 & 3**

Runs on a daily schedule. Queries `loan_accounts` for EMIs due in 10 days (Step 1) and 1 day (Step 3). Sends an SMS reminder via Twilio and upserts a `PRE_DUE` record in `case_state`.

**Key nodes:** `Daily EMI Check` → `Get Due Loans` → `Build SMS Text` → `Send SMS via Twilio` → `Upsert Case State`

---

### wf_pre_due_voice (`02_wf_pre_due_voice.json`)

**Phase 1 — Pre-Due | Step 2**

Runs on a daily schedule. Queries for EMIs due in 5 days. Places an outbound Twilio voice call. Serves TwiML (`/webhook/twiml/pre-due`) that delivers a voice reminder asking the customer to confirm awareness.

**Key nodes:** `Daily T-5 Check` → `Get T-5 Loans` → `Place Pre-Due Call` → `TwiML Pre-Due Script` → `Return TwiML`

---

### wf_bounce_detection (`03_wf_bounce_detection.json`)

**Phase 2 — Bounce Response | Step 4**

Triggered by the Orchestrator when `POST /webhook/nach-bounce` arrives. Runs in parallel:
- Marks `case_status = BOUNCED`, sets `risk_priority = HIGH`, `delinquency_flag = true`
- Creates a real Razorpay payment link via Code node (test mode, `rzp.io/...`)
- Sends an immediate bounce alert SMS with the payment link

**Key nodes:** `Parse NACH Return` → `Mark Case BOUNCED` + `Elevate Risk Priority` + `Create Payment Link` → `Send Bounce Alert SMS` → `Save Payment Link`

---

### wf_voice_bot_bounce (`04_wf_voice_bot_bounce.json`)

**Phase 2 — Bounce Response | Step 5**

Two entry points:
1. **Scheduled (9 AM daily):** Queries for cases that bounced yesterday. Places an outbound discovery call via Twilio. Serves TwiML (`POST /webhook/twiml/bounce-discovery`) with Alice voice saying "E M I" correctly. `<Record recordingStatusCallback>` captures only the customer's response after the beep.
2. **Webhook (`/webhook/voice-outcome`):** Receives the Twilio `recordingStatusCallback` (fires when recording is available). Downloads the MP3, transcribes with Sarvam AI Saaras v3 via a Code node (manual multipart). Sends transcript to Lambda for **Claude LLM reason analysis** (not keyword matching). Saves recording to S3. If account is seized → sends alternate Razorpay payment SMS.

**Mock bypass:** If `RecordingUrl == "mock"` in the payload, uses the `transcript` field directly — allows curl testing without a real call.

**Reason codes:** `CUSTOMER_STATED_ACCT_SEIZED`, `INSUFFICIENT_FUNDS`, `WRONG_ACCOUNT`, `UNKNOWN` — classified by Claude with confidence + explanation stored in DB.

**Key nodes:** `Place Bounce Discovery Call` → `Build TwiML` → `Voice Outcome Webhook` → `Respond to Twilio` → `Is Mock Recording?` → `Download Recording` → `Transcribe with Saaras v3` → `LLM Reason Analysis` → `Sanitize for SQL` → `Write Reason Code`

---

### wf_ocr_screenshot (`05_wf_ocr_screenshot.json`)

**Phase 2 — Bounce Response | Step 6**

Triggered by the Orchestrator when a WhatsApp image arrives (`/webhook/whatsapp-inbound`). Extracts the image URL from the Twilio payload, downloads it, uploads to S3, runs AWS Rekognition `DetectText`, parses the extracted text for bank name and error classification, writes OCR evidence to `case_state`.

If confidence < threshold → asks customer to resend a clearer image.

**Key nodes:** `Extract Image URL` → `Has Image?` → `Find Case by Phone` → `Download Screenshot` → `Generate S3 Key` → `Upload to S3` → `Run Rekognition OCR` → `Parse OCR Result` → `Confidence Check` → `Write OCR Evidence`

> **Note:** AWS Textract `DetectDocumentText` is not available in `ap-south-1`. Replaced with
> Rekognition `DetectText` which is available and sufficient for reading bank error screenshots.

---

### wf_field_recommend (`06_wf_field_recommend.json`)

**Phase 3 — Field Resolution | Step 7**

Called by the Orchestrator when `case_status = OCR_CONFIRMED`. Queries `case_state` and `field_agents` to find the nearest available agent (Ramesh, 2.3 km hardcoded). Builds a recommendation card. Sends an SMS to the supervisor with a one-click approval URL. Waits for supervisor approval via webhook (`/webhook/supervisor-approve`). On approval → marks `FIELD_DISPATCHED` → calls `wf_field_collection`.

**Human-in-the-loop:** Case pauses here until the supervisor clicks the approval link. Uses the two-execution handoff pattern (not a Wait node — see Open Decisions).

**Key nodes:** `Get Case and Agent` → `Build Recommendation Card` → `Save Resume Token` → `Notify Supervisor` → `Supervisor Approve Webhook` → `Mark Field Dispatched` → `Trigger Field Collection`

---

### wf_field_collection (`07_wf_field_collection.json`)

**Phase 3 — Field Resolution | Step 8**

Called by `wf_field_recommend` after supervisor approval. Builds a dispatch brief, attempts to push to the field agent app (silently fails — no backend exists yet). Generates a receipt number. Marks case as `COLLECTED`. Sends a WhatsApp receipt to the customer. Calls `wf_case_analysis`.

**Key nodes:** `Get Case Details` → `Build Dispatch Brief` → `Push to Field Agent App` → `Generate Receipt` → `Mark COLLECTED` → `Send WhatsApp Receipt` → `Trigger Case Analysis`

---

### wf_case_analysis (`08_wf_case_analysis.json`)

**Phase 4 — NACH Rehab | Step 9**

Called by `wf_field_collection` after cash is collected. Reads the full case thread from PostgreSQL. Sends case data to the **`case-analysis-bedrock` Lambda proxy** via HTTP Request (`POST CASE_ANALYSIS_API_URL`). Lambda fetches the `collections-case-analysis` prompt from Bedrock Prompt Management, substitutes case variables, and calls Claude via the Converse API. Returns `resolution_path`, `case_summary`, and `tele_brief`. Sanitizes AI output for SQL, writes to `case_state`, and calls `wf_tele_rehab`.

**AI resolution paths:** `NACH_REREGISTER`, `LEGAL_ACTION`, `PAYMENT_PLAN`, `MANUAL_REVIEW`

**Lambda note:** n8n's HTTP Request node had a SigV4 service name bug for Bedrock. Replaced with a Lambda proxy (`case-analysis-bedrock`) behind API Gateway — n8n uses a plain HTTP POST with an API key, no AWS signing in n8n.

**Key nodes:** `Get Full Case Thread` → `Build Case Payload` → `Call Analysis Lambda` → `Sanitize for SQL` → `Write Resolution Path` → `Trigger Tele Rehab`

---

### wf_tele_rehab (`09_wf_tele_rehab.json`)

**Phase 4 — NACH Rehab | Step 10**

Called by `wf_case_analysis`. Reads the AI-generated brief. Sends an SMS with the case brief to the tele-caller. Waits for the e-mandate submission webhook (`/webhook/emandate-submitted`). Writes the new NACH details (bank, account last 4, mandate type) to `case_state` and sets `case_status = NACH_REREGISTERED`.

**Human-in-the-loop:** Tele-caller Anjali makes the call, guides Prem through e-mandate registration, and hits the webhook when done.

**Key nodes:** `Get Case and Brief` → `Send Brief to Tele Team` → `Emandate Submitted Webhook` → `Write New NACH Details`

---

### wf_next_cycle_monitor (`10_wf_next_cycle_monitor.json`)

**Phase 5 — Next Cycle | Steps 11–13**

Three entry points:
1. **Called by Orchestrator when `NACH_REREGISTERED`** → sets `case_status = NEXT_CYCLE`
2. **Daily schedule** → sends a WhatsApp reminder to cases in `NEXT_CYCLE` status with a fallback UPI payment link
3. **Webhook (`/webhook/nach-success`)** → receives NACH success event, closes the case, clears `risk_priority = NORMAL`, `delinquency_flag = false`

**Key nodes:** `NACH Success Webhook` → `Parse NACH Success` → `Close Case` | `Daily Next Cycle Check` → `Get Next Cycle Cases` → `Send Next Cycle WhatsApp`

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

Update `WEBHOOK_URL` in n8n UI → Settings → Variables, then:

```
PowerShell: python scripts/activate_workflows.py
```

**Trigger the demo (bounce detection):**

```bash
# Git Bash
curl -s -X POST "https://<your-ngrok-url>/webhook/nach-bounce" \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","return_code":"RTRN-005","return_reason":"Technical failure","amount":12400}'
```

See `todo.md` for the full 13-step end-to-end test curl sequence.

---

## Open Decisions

8 technical decisions pending collaborator input — see **[docs/open-decisions.md](docs/open-decisions.md)**:

| # | Issue | Status |
|---|---|---|
| 1 | Bedrock SigV4 signing | ✅ Fixed — Lambda proxy (`case-analysis-bedrock`), no SigV4 in n8n |
| 2 | n8n Wait node bug | Workaround — two-execution handoff |
| 3 | Razorpay payment links | ✅ Fixed — real Razorpay links in all 3 workflows |
| 4 | Field agent app backend | Stub — no backend yet |
| 5 | Workflow auto-chaining | Partial — 2 gaps remain (OCR→field, tele→next cycle) |
| 6 | Textract vs Rekognition | ✅ Fixed — using Rekognition |
| 7 | ngrok URL management | Workaround — update `$vars.WEBHOOK_URL` |
| 8 | Sarvam AI live test | ✅ Fixed — E2E verified with real call + S3 recording |

---

## Known Limitations (Demo Build)

| Issue | Production Fix |
|---|---|
| SQL injection via template interpolation in all Postgres nodes | Parameterized queries (`$1`, `$2`) |
| `loan_accounts` / `field_agents` are stub tables | Replace with CRM / field app APIs |
| Distance calculation hardcoded at 2.3 km | Google Maps / AWS Location Distance Matrix API |
| Only one bounce reason handled (`RTRN-005` account seizure) | Add reason-code branching for `RTRN-001`, `RTRN-003`, `RTRN-007` |
| ngrok URL changes on every restart | Deploy n8n on EC2/ECS with real domain |
| No retry logic on failed API calls | Add error handling nodes + exponential backoff |
| `wf_next_cycle_monitor` processes only first loan when multiple in NEXT_CYCLE | Add SplitInBatches node |

---

## Key Files Reference

| File | Purpose |
|---|---|
| `SETUP.md` | Step-by-step setup guide — start here |
| `PREREQUISITE.md` | Business spec: 10 agents, 13 steps, 5 phases, design principles |
| `todo.md` | Project roadmap, current status, full E2E test curl commands |
| `docs/open-decisions.md` | Technical decisions pending review |
| `docs/session-2026-05-14-e2e-setup.md` | Full log of the E2E setup session — every bug hit and fixed |
| `.env.example` | All required environment variables with descriptions |
| `prem-kumar-seized-account.html` | Interactive 13-step demo storyboard — open in browser |
