# Collections Orchestration — Project Roadmap & TODO

> This file is the single source of truth for what has been built, what needs doing, and where everything lives.

---

## Project in One Line

An automated collections system for personal loans — when a customer's NACH (auto-debit) bounces, the system detects it, discovers why, recovers the payment, fixes the root cause, and verifies the fix. Built on n8n 2.20.6 + PostgreSQL 16, running locally on Docker.

---

## Where to Find Everything

| Artifact | Path | Purpose |
|---|---|---|
| **Storyboard (source of truth)** | `prem-kumar-seized-account.html` | Interactive 13-step journey of the Prem Kumar demo scenario. Open in browser, navigate with arrow keys. |
| **Business spec** | `PREREQUISITE.md` | Ground truth: 10 agents, 4 patterns, 5 phases, 13 steps, data touchpoints, design principles. Read before touching any workflow. |
| **Design spec** | `docs/superpowers/specs/2026-05-12-collections-orchestration-n8n-design.md` | Architecture decisions: Docker setup, workflow structure, data model, external service wiring, stub dependency map. |
| **Infrastructure plan** | `docs/superpowers/plans/2026-05-12-infrastructure-plan.md` | Step-by-step plan for Docker + Postgres + n8n setup (Plan 1 of 2). |
| **Workflows plan** | `docs/superpowers/plans/2026-05-12-workflows-plan.md` | Step-by-step plan for all 11 n8n workflows (Plan 2 of 2). Node-level specs and test commands. |
| **n8n workflows** | `n8n/workflows/` | JSON files for all 12 workflows. Import via `bash n8n/import.sh`. |
| **Import script** | `n8n/import.sh` | Re-imports all workflows to a fresh n8n instance. Run from repo root. |
| **DB schema** | `postgres/init/01_case_state.sql` | `case_state` table — central state store. |
| **Stub tables** | `postgres/init/02_stub_tables.sql` | `loan_accounts` + `field_agents` (demo stubs — see replacements below). |
| **Seed data** | `postgres/init/03_seed.sql` | Prem Kumar + Ramesh seeded for demo. |
| **Docker setup** | `docker-compose.yml` | n8n 2.20.6 + Postgres 16 + pgAdmin 4.8.6. |
| **Env template** | `.env.example` | Copy to `.env` and fill in. Never commit `.env`. |

---

## How the Documents Connect

```
prem-kumar-seized-account.html   ← The "why" (demo storyboard)
         ↓
PREREQUISITE.md                  ← The "what" (business spec, agents, steps)
         ↓
2026-05-12-...-design.md         ← The "how" (architecture, data model, services)
         ↓
2026-05-12-infrastructure-plan.md  ← The "build it" (Docker, Postgres, n8n base)
2026-05-12-workflows-plan.md       ← The "build it" (all 11 workflows, node specs)
         ↓
n8n/workflows/*.json             ← The built artifacts
```

---

## ⏰ Pick Up Here (2026-05-21)

### What was fully verified this session (2026-05-21)

| Step | Result |
|---|---|
| Voice bot call placed (Twilio outbound) | ✅ Real call received on +910000000000 |
| TwiML served via POST webhook (Polly/Alice) | ✅ Fixed GET→POST; "E M I" pronunciation correct |
| Customer recording (post-beep only) | ✅ `<Record recordingStatusCallback>` — no IVR bleed |
| Sarvam AI Saaras v3 transcription | ✅ Code node with manual multipart; Hindi+English |
| Claude voice analysis → reason_code | ✅ `CUSTOMER_STATED_ACCT_SEIZED` / `INSUFFICIENT_FUNDS` with HIGH confidence |
| Recording uploaded to S3 | ✅ `voice/recordings/LOAN-PK-2024-001/....mp3` in your-collections-bucket |
| SQL sanitisation (single quotes in AI output) | ✅ Sanitize for SQL node before every Postgres write |
| Razorpay in voice bot + next cycle monitor | ✅ Real payment links replacing all mocks |
| Bedrock Prompt Management | ✅ `collections-case-analysis` + `collections-voice-analysis` deployed |

### What still needs testing

**Priority 1 — WhatsApp OCR (Step 6)**

Send a bank error screenshot to the Twilio WhatsApp sandbox number:
1. WhatsApp sandbox opt-in: send the sandbox join word to `+14155238886`
2. Send a photo of any bank seizure / error notice to that number

**Priority 2 — Auto-chaining gaps (Issue #5)**

Two links still require manual curl:
- After `wf_ocr_screenshot` sets `OCR_CONFIRMED` → needs to auto-trigger `wf_field_recommend`
- After `wf_tele_rehab` sets `NACH_REREGISTERED` → needs to auto-trigger `wf_next_cycle_monitor`

Fix: add HTTP Request node at the end of each to call the Orchestrator webhook.

**Priority 3 — Full 13-step uninterrupted chain**

Never run as one unbroken sequence. Requires Priority 1 and 2 done first.

### Returning session startup

```bash
# Git Bash — window 1
docker compose up -d

# Git Bash — window 2 (keep open)
ngrok http 5679
```

Update `WEBHOOK_URL` in n8n UI → Settings → Variables if ngrok URL changed, then:

```
PowerShell: python scripts/activate_workflows.py
```

### Reset demo case for fresh voice bot test

```bash
docker compose exec postgres psql -U n8n -d n8n -c "UPDATE case_state SET case_status='BOUNCED', bounce_date=CURRENT_DATE-1, reason_code=NULL, voice_call_summary=NULL, voice_recording_s3_url=NULL, voice_reason_confidence=NULL, voice_reason_explanation=NULL WHERE loan_id='LOAN-PK-2024-001';"
```

---

## Current Status

### ✅ Plan 1: Infrastructure — DONE

| Component | Status | Notes |
|---|---|---|
| docker-compose.yml (n8n + Postgres + pgAdmin) | ✅ Done | n8n 2.20.6, Postgres 16, pgAdmin 8.6 |
| `.env` setup | ✅ Done | See `.env.example` for required vars |
| Postgres schema (`case_state`) | ✅ Done | 42 cols, 3 indexes, updated_at trigger |
| Stub tables (`loan_accounts`, `field_agents`) | ✅ Done | Marked STUB, with dependency map |
| Seed data (Prem Kumar + Ramesh) | ✅ Done | `LOAN-PK-2024-001`, emi=₹12,400 |
| ngrok tunnel | ✅ Running | Update `.env` WEBHOOK_URL each restart |
| n8n credentials configured | ✅ Done | Postgres, AWS, Twilio, Sarvam AI, Razorpay |

### ✅ Plan 2: Workflows — DONE (imported, credentialed, active, partially E2E tested)

| Workflow | File | n8n ID | Status |
|---|---|---|---|
| Orchestrator | `00_orchestrator.json` | `C96gREOfTCpqLCgU` | ✅ Active |
| wf_pre_due_sms | `01_wf_pre_due_sms.json` | `dcSCZt3CWMUDtjM7` | ✅ Active |
| wf_pre_due_voice | `02_wf_pre_due_voice.json` | `EpsXK7ryZNAM1fW5` | ✅ Active |
| wf_bounce_detection | `03_wf_bounce_detection.json` | `Kj1juYdaVnUVbdZs` | ✅ E2E tested (real Razorpay link + SMS) |
| wf_voice_bot_bounce | `04_wf_voice_bot_bounce.json` | `zRRUH2iHZbjHT0vu` | ✅ E2E tested (real call, Sarvam AI, Claude LLM, S3 recording) |
| wf_ocr_screenshot | `05_wf_ocr_screenshot.json` | `60DImtj9LWO1OcdU` | ⏭ Untested — needs WhatsApp sandbox opt-in |
| wf_field_recommend | `06_wf_field_recommend.json` | `tmWaX2dsOl8EpCUg` | ⏭ Untested E2E (supervisor SMS untested on phone) |
| wf_field_collection | `07_wf_field_collection.json` | `TR9yruC9BOI2QIVF` | ✅ E2E tested via curl |
| wf_case_analysis | `08_wf_case_analysis.json` | `eTsbTJ8avBu5C05v` | ✅ E2E tested (Lambda → Bedrock → DB) |
| wf_tele_rehab | `09_wf_tele_rehab.json` | `SEn8XBdGgnBXeqOp` | ✅ E2E tested via curl |
| wf_next_cycle_monitor | `10_wf_next_cycle_monitor.json` | `vnTGXdSRRaqfC3a5` | ✅ E2E tested (CLOSED, flags cleared) |

### ✅ Plan 3: Lambda Bedrock Proxy — DONE (2026-05-20)

| Component | Status | Notes |
|---|---|---|
| `lambda/case_analysis/handler.py` | ✅ Deployed | Python 3.12, calls Bedrock, strips markdown fences |
| `scripts/deploy_lambda.py` | ✅ Run | IAM role + Lambda + API Gateway + API key created |
| Lambda URL wired into n8n | ✅ Done | `CASE_ANALYSIS_API_URL` set via DB fallback in `setup_n8n.py` |
| Bedrock IAM policy | ✅ Fixed | `Resource: "*"` — inference profile ARN needed wildcard |

### ✅ Plan 4: Razorpay Payment Links — DONE (2026-05-20/21)

| Component | Status | Notes |
|---|---|---|
| Razorpay test account | ✅ Created | Test keys, no KYC needed |
| `wf_bounce_detection` — bounce alert link | ✅ Live | `rzp.io/...` link confirmed on phone |
| `wf_voice_bot_bounce` — alternate payment link | ✅ Live | Was mocked; now real Razorpay |
| `wf_next_cycle_monitor` — fallback payment link | ✅ Live | Was mocked; now real Razorpay |

### ✅ Plan 5: Voice Bot E2E — DONE (2026-05-21)

| Component | Status | Notes |
|---|---|---|
| Outbound Twilio call + TwiML (POST) | ✅ Working | GET→POST fix; Polly.Aditi needs paid acct, using Alice with "E M I" |
| Sarvam AI transcription | ✅ Working | Code node with manual multipart (formBinaryData not supported in 2.20.6) |
| `<Record recordingStatusCallback>` | ✅ Working | Customer-only audio; call-level recording caused IVR bleed |
| Claude LLM reason analysis | ✅ Working | `collections-voice-analysis` prompt in Bedrock Prompt Management |
| MP3 upload to S3 | ✅ Working | `.mp3` suffix fix + `s3:PutObject` IAM policy |
| SQL sanitisation | ✅ Working | `Sanitize for SQL` node before every LLM/OCR Postgres write |
| New DB columns | ✅ Done | `voice_recording_s3_url`, `voice_reason_confidence`, `voice_reason_explanation` |

---

## 🔧 Before First Run — Manual Steps Required

These must be done in the n8n UI before activating any workflow:

### Credentials (Settings → Credentials)
- Reassign `Collections Postgres` to all Postgres nodes (credential IDs are placeholder `"1"`)
- Reassign `Collections Twilio` to all Twilio nodes (placeholder `"2"`)
- Reassign `Collections Razorpay` to all Razorpay nodes (placeholder `"3"`)
- Reassign `Voice Bot API (Sarvam AI)` to all Sarvam AI nodes (placeholder `"4"`)
- Reassign `Collections AWS` to all AWS Textract/Bedrock/S3 nodes (placeholder `"5"`)

### Placeholder values (open each workflow in n8n UI)
| Placeholder | Replace with | Workflow(s) |
|---|---|---|
| `REPLACE_WITH_TWILIO_NUMBER` | Your Twilio Indian number (e.g. `+919XXXXXXXXX`) | All voice/SMS workflows |
| `REPLACE_WITH_TWILIO_WHATSAPP_NUMBER` | Your Twilio WhatsApp number (e.g. `+14155238886`) | wf_field_collection, wf_next_cycle_monitor |
| `REPLACE_WITH_SUPERVISOR_PHONE` | Supervisor's WhatsApp number | wf_field_recommend |
| `REPLACE_WITH_TELE_CALLER_PHONE` | Anjali's phone number | wf_tele_rehab |
| `REPLACE_WITH_BUCKET_NAME` | Your S3 bucket name | wf_ocr_screenshot (2 occurrences) |

### AWS Bedrock
- Enable model `global.anthropic.claude-sonnet-4-6` in AWS Console → Bedrock → Model access → ap-south-1

---

## 🧪 End-to-End Test Sequence

Reset Prem Kumar's case, then fire these curl commands in order:

```bash
# 0. Reset
docker compose exec postgres psql -U n8n -d n8n -c \
  "DELETE FROM case_state WHERE loan_id='LOAN-PK-2024-001';"

# 1. Trigger bounce (Step 4)
curl -X POST https://YOUR_NGROK_URL/webhook/nach-bounce \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","return_code":"RTRN-005","return_reason":"Technical failure","amount":12400}'

# 2. Simulate voice outcome (Step 5)
curl -X POST https://YOUR_NGROK_URL/webhook/voice-outcome \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","transcript":"My bank account has been seized","RecordingUrl":"mock","CustomField":"{\"loan_id\":\"LOAN-PK-2024-001\"}"}'

# 3. Simulate WhatsApp screenshot (Step 6)
# Requires real Twilio WhatsApp inbound or mock with MediaUrl0

# 4. Trigger field recommend manually in n8n UI with {"loan_id":"LOAN-PK-2024-001"}
# Then open supervisor approval URL from SMS → click approve

# 5. Simulate field collected (Step 8)
curl -X POST "https://YOUR_NGROK_URL/webhook-waiting/field-collected-LOAN-PK-2024-001" \
  -H "Content-Type: application/json" -d '{"collected":true}'

# 6. Simulate e-mandate done (Step 10)
curl -X POST "https://YOUR_NGROK_URL/webhook-waiting/emandate-LOAN-PK-2024-001" \
  -H "Content-Type: application/json" \
  -d '{"new_bank":"ICICI","account_last4":"4721","mandate_type":"E-mandate (net banking)","tele_caller_name":"Anjali"}'

# 7. Simulate NACH success (Step 13)
curl -X POST https://YOUR_NGROK_URL/webhook/nach-success \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","status":"SUCCESS","amount":12400,"account_last4":"4721"}'

# Final check
docker compose exec postgres psql -U n8n -d n8n -c \
  "SELECT loan_id, case_status, risk_priority, delinquency_flag, ai_resolution_path, new_nach_bank, case_closed_at FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
# Expected: case_status=CLOSED, risk_priority=NORMAL, delinquency_flag=false
```

---

## 🔴 Known Limitations (Demo Build)

These are intentional demo compromises — marked in code with `# STUB` or `# SWAPPABLE`. Fix before production.

| Issue | Where | Production Fix |
|---|---|---|
| SQL injection via template interpolation | All Postgres nodes | Parameterized queries (`$1`, `$2`) in n8n Postgres node |
| `loan_accounts` is a stub table | `02_stub_tables.sql` | Replace with CRM / loan DB API calls |
| `field_agents` is a stub table | `02_stub_tables.sql` | Replace with field agent mobile app backend API |
| Distance calculation is hardcoded 2.3km | `wf_field_recommend` | Google Maps / AWS Location Distance Matrix API |
| Voice bot vendor is Twilio + Sarvam AI | `wf_pre_due_voice`, `wf_voice_bot_bounce` | SWAPPABLE — any telephony + STT provider |
| `wf_next_cycle_monitor` processes only first loan when multiple in NEXT_CYCLE | `wf_next_cycle_monitor` | Add SplitInBatches node after Postgres query |
| ngrok URL changes on every restart | `.env` WEBHOOK_URL | Deploy n8n on EC2/ECS with real domain |
| Only one bounce reason branch (account seizure) | All workflows | Add reason-code branching for other RTRN codes |
| No retry logic on failed API calls | All workflows | Add n8n error handling nodes + exponential backoff |

---

## 🔧 Pending Workflow Fixes (2026-05-26)

These gaps were found during live E2E demo testing. Must fix before next investor demo.

### Fix 1 — Razorpay early payment → skip field dispatch
**Problem:** Customer sometimes pays via the Razorpay SMS link right after bounce detection. The system currently dispatches a field agent regardless, which wastes resources and makes the demo logic look broken.

**Fix:**
- Add a Razorpay payment webhook handler in n8n (`webhook/razorpay-payment`)
- When Razorpay POSTs a payment confirmation → mark case `COLLECTED`, skip field dispatch entirely
- Jump straight to `wf_case_analysis` (AI analysis → NACH rehab → NEXT_CYCLE → CLOSED)
- Add a check in `wf_field_recommend` — if `payment_link_url` was already paid, skip

**Files to change:** `00_orchestrator.json`, `03_wf_bounce_detection.json`, `06_wf_field_recommend.json`

- [ ] Add `razorpay-payment` webhook node to orchestrator
- [ ] Mark case COLLECTED + trigger case analysis when payment confirmed
- [ ] Skip field recommend if already paid

---

### Fix 2 — Field agent sends Razorpay payment link on dispatch
**Problem:** When field agent is dispatched, there's no digital payment option. Agent can only collect cash. For the demo, adding a UPI/Razorpay link gives the customer an alternate option before the agent arrives.

**Fix:**
- In `wf_field_collection.json` or the dispatch step in `wf_field_recommend.json`, send the customer a WhatsApp message with a Razorpay payment link when agent is dispatched
- Message: "Our agent {name} will visit you shortly. You can also pay online before they arrive: {link}"

**Files to change:** `07_wf_field_collection.json`

- [ ] Add Razorpay link creation node in field dispatch flow
- [ ] Send WhatsApp with payment option + agent arrival notice

---

## 🚀 Future Plans (Phase 2+)

### Phase 2: Production Hardening
- [ ] Replace stub tables with real CRM + field app APIs
- [ ] Add parameterized SQL queries (no template interpolation)
- [ ] Add error handling / retry nodes to all workflows
- [ ] Deploy n8n on AWS EC2 or ECS (remove ngrok)
- [ ] Add Distance Matrix API for real geo-matching
- [ ] Enable multi-loan-per-cycle support in `wf_next_cycle_monitor`

### Phase 3: Multi-Reason-Code Support
- [ ] Handle `RTRN-001` (insufficient funds) — different flow, no field visit
- [ ] Handle `RTRN-003` (account closed) — redirect to alternate account immediately
- [ ] Handle `RTRN-007` (mandate cancelled) — re-register NACH without field visit
- [ ] Add reason-code branching in Orchestrator Switch node

### Phase 4: Compliance & Scale
- [ ] DND (Do Not Disturb) registry check before calls/SMS
- [ ] RBI fair-practice compliance: cooling-off periods, max contact frequency
- [ ] Multi-lender / multi-tenant support
- [ ] Audit trail: log all outbound communications per customer
- [ ] WhatsApp Business API (production) — replace Twilio WhatsApp sandbox

### Phase 6: Collections Dashboard (Product UI)

Build a polished, investor-ready frontend that shows how the final product looks and how a collections team uses it day-to-day. This replaces raw curl commands and DB queries with an actual product interface.

**Tech stack:**
- React + Vite + TypeScript
- Tailwind CSS
- Helvetica font
- ~~AWS Cognito~~ — skip auth for now, add later
- Modern, minimal UI — polished enough to show clients and investors

**Views to build:**

| View | Description |
|---|---|
| **Case List** | All active cases — status badge, risk priority, customer name, EMI amount, days since bounce, sortable/filterable |
| **Case Detail** | Full case timeline — every stage from PRE_DUE → CLOSED with timestamps, evidence (OCR text, voice transcript, AI summary), current status highlighted |
| **Workflow Visualizer** | Live visualization of the n8n workflow — 11 nodes rendered as a flow diagram, each node lights up with its current state as a case progresses through it. Shows the full automation in one place. |
| **Supervisor Approval** | Replaces the raw webhook URL — shows field agent recommendation card, one-click approve/reject with notes |
| **Tele-caller Dashboard** | Shows AI brief for the case, e-mandate submission form (replaces curl to `/webhook/emandate-submitted`) |

**API layer:**
- FastAPI or Express backend sitting between React and PostgreSQL
- Endpoints: `GET /cases`, `GET /cases/:loan_id`, `POST /cases/:loan_id/approve-field`, `POST /cases/:loan_id/submit-emandate`
- Connects to the same Docker Postgres already running

**Notes:**
- Do E2E workflow testing first before building this
- The DB schema (`case_state` 42 cols) is the source of truth for all UI data
- Supervisor approval and tele-caller e-mandate submission should go through this UI, not raw webhooks
- Auth (Cognito) to be added in a later phase once the UI is functional

### Phase 5: Intelligence Upgrades
- [ ] Use Sarvam AI TTS (`bulbul:v2`) in Twilio `<Say>` via dynamic TwiML (Polly.Aditi needs paid Twilio)
- [x] ~~Replace keyword-based reason extraction with Bedrock Claude analysis of transcript~~ — Done (voice-analysis prompt in Bedrock PM)
- [ ] Add predictive bounce detection (pre-bounce risk scoring before EMI date)
- [ ] Fine-tune Bedrock prompts with real case outcomes

---

## Stack Reference

| Service | Provider | Credential in n8n | Swappable? |
|---|---|---|---|
| Workflow engine | n8n 2.20.6 | — | — |
| Database | PostgreSQL 16 (Docker) | Collections Postgres | No |
| SMS | Twilio | Collections Twilio | No (vendor can change) |
| WhatsApp | Twilio WhatsApp | Collections Twilio | No |
| Voice calls | Twilio Programmable Voice | Collections Twilio | **YES** |
| Speech-to-text | Sarvam AI Saaras v3 | Voice Bot API (Sarvam AI) | **YES** |
| OCR | AWS Rekognition DetectText | Collections AWS | No |
| AI case analysis | AWS Bedrock via Lambda proxy (`case-analysis-bedrock`) | Collections AWS + Case Analysis API Key | No |
| Voice analysis | AWS Bedrock via Lambda proxy (same) | Case Analysis API Key | No |
| Screenshot + recording storage | AWS S3 (`your-collections-bucket`) | Collections AWS | No |
| Payment links | Razorpay (test mode, real links) | Collections Razorpay | No |
| Supervisor approval | n8n Wait node + Form | Built-in | Could become Slack |
| Local tunnel | ngrok | — | Replace with real domain |
