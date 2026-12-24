# Session Log — 2026-05-20

> **Historical log (May 2026).** n8n Variables (`$vars`), `GET` approval links and the curl sequence below were replaced in the
> December 2026 workflow repair: settings are now container environment variables and webhooks need the `x-internal-key`
> header. See `SETUP.md` and `docs/superpowers/specs/2026-12-23-workflow-repair-design.md`.

**Branch:** `main`  
**Scope:** Razorpay payment links (Issue #3), Lambda Bedrock proxy (Issue #1), demo phone configuration, n8n sandbox fixes, partial E2E verification.

---

## 1. Session Start — Open Decisions Review

Read `docs/open-decisions.md` and reconciled against git log. Found the doc was stale:
- Issue #1 (Bedrock SigV4) marked "Mocked" in doc but commit `5b7582a` had already fixed it with a manual SigV4 Code node
- Issue #3 (Razorpay) still mocked — no KYC, placeholder URL in SMS
- Issue #5 (auto-chaining) still partially manual
- Issue #8 (Sarvam AI) integrated but untested E2E

Decided to: (1) design + implement Lambda proxy for Bedrock (cleaner than SigV4 code), (2) get Razorpay test keys working, (3) deploy and verify.

---

## 2. Lambda Bedrock Proxy — Design & Implementation

### Why Lambda instead of the existing SigV4 Code node
The existing `Call AWS Bedrock Claude` Code node had ~60 lines of manual SigV4 signing. Decision: replace with a Lambda (`case-analysis-bedrock`) behind API Gateway so n8n makes a plain HTTP POST with an API key — no AWS signing in n8n at all.

### Files created
- `lambda/case_analysis/handler.py` — Python 3.12 Lambda, calls Bedrock, parses response
- `lambda/case_analysis/test_handler.py` — 6 unit tests (mock boto3), all passing
- `lambda/case_analysis/config/prompts/case-analysis-prompt.json` — Bedrock-style prompt JSON (matches Credit Saison call-analysis-prompt.json format)
- `lambda/case_analysis/config/iam/trust_policy.json` — Lambda trust policy
- `lambda/case_analysis/config/iam/bedrock_invoke_policy.json` — Bedrock invoke permission
- `lambda/case_analysis/config/api/api_spec.json` — API contract reference
- `lambda/case_analysis/config/events/test_event.json` — test payload for local Lambda testing
- `scripts/deploy_lambda.py` — one-shot boto3: IAM role + Lambda + API Gateway + usage plan + API key. Reads IAM policies from config/iam/ files.

### Workflow change: wf_case_analysis
- Removed: `Call AWS Bedrock Claude` Code node (SigV4 signing)
- Removed: `Parse AI Response` Code node
- Added: `Call Analysis Lambda` HTTP Request node → `POST $vars.CASE_ANALYSIS_API_URL`, credential: `Case Analysis API Key` (httpHeaderAuth, x-api-key header)

### setup_n8n.py changes
- Added `Case Analysis API Key` credential (httpHeaderAuth type)
- Added `CASE_ANALYSIS_API_URL` to N8N_VARIABLES list
- Added DB fallback for n8n variables (community edition blocks `/api/v1/variables` with HTTP 403 → falls back to `docker compose exec postgres psql` INSERT)

### docker-compose.yml cleanup
- Removed `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `N8N_BLOCK_ENV_ACCESS_IN_NODE` from n8n env block (no longer needed for Bedrock — Lambda handles it)

---

## 3. Razorpay Payment Links — Issue #3 Fixed

### Background
Razorpay test mode was assumed to need KYC/PAN. In fact **test mode API keys (`rzp_test_*`) are available immediately after signup with no KYC required**.

### What was done
1. Created Razorpay account, got test Key ID + Key Secret
2. Added `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` to `.env`
3. Replaced mock Set node in `wf_bounce_detection` with a Code node calling `POST /v1/payment_links/` directly

### Gotchas hit (all fixed)
| Issue | Fix |
|---|---|
| n8n `httpBasicAuth` predefined credential doesn't apply Authorization header in HTTP Request nodes | Switched to Code node with manual `Buffer.from(key+':'+secret).toString('base64')` |
| `require('https')` blocked in n8n Code node sandbox | Added `NODE_FUNCTION_ALLOW_BUILTIN=https,crypto` to docker-compose n8n env |
| `process.env` blocked in Code node sandbox | Use `$env.RAZORPAY_KEY_ID` and `$env.RAZORPAY_KEY_SECRET` instead |
| `$env.VAR` only works if the var is explicitly in docker-compose env block | Added `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `TWILIO_PHONE_NUMBER` to docker-compose |
| Razorpay `reference_id` must be unique per payment link | Appended `Date.now()` timestamp: `loan_id + '-' + Date.now()` |

### Result
Bounce detection flow end-to-end: received real Twilio SMS with `rzp.io/...` payment link on phone. ✅

---

## 4. Demo Phone Configuration

### Problem
a fake placeholder number was hardcoded in `postgres/init/03_seed.sql`. All SMS/voice went to a fake number.

### Fix
- Added `DEMO_CUSTOMER_PHONE` to `.env.example` and `.env`
- Updated `03_seed.sql` to use `+91REPLACEME` placeholder
- Added Step 4 to `setup_n8n.py`: reads `DEMO_CUSTOMER_PHONE` from `.env`, runs `docker compose exec postgres psql` to UPDATE both `loan_accounts` and `case_state`
- `wf_field_recommend` `Notify Supervisor` node: replaced `$vars.SUPERVISOR_PHONE` with `$json.customer_phone` from DB — all demo notifications (customer SMS, supervisor approval, field dispatch, WhatsApp) now go to the single `DEMO_CUSTOMER_PHONE`

---

## 5. n8n Variables — Community Edition Fix

### Problem
`setup_n8n.py` Step 1 always fails with HTTP 403 on community edition. The existing code just skipped. Variables like `WEBHOOK_URL`, `CASE_ANALYSIS_API_URL` were never actually set.

### Fix
Added `_set_variables_via_db()` fallback to `setup_n8n.py`:
- When `/api/v1/variables` returns 403, falls back to direct INSERT into n8n's `variables` PostgreSQL table
- Uses `docker compose exec postgres psql` with correct conflict target (`WHERE "projectId" IS NULL`)
- Sets: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `WEBHOOK_URL`, `CASE_ANALYSIS_API_URL`

---

## 6. Lambda Deployment

```
PowerShell: python scripts/deploy_lambda.py
```

Output:
```
+ IAM role created: case-analysis-bedrock-role
+ Lambda created: case-analysis-bedrock
+ API Gateway created: collections-api (id=<API_ID>)
+ Resource /analyze created
+ POST method + Lambda proxy integration created
+ Deployed to stage: prod
+ Usage plan created
+ API key created

CASE_ANALYSIS_API_URL=https://<API_ID>.execute-api.ap-south-1.amazonaws.com/prod/analyze
CASE_ANALYSIS_API_KEY=<CASE_ANALYSIS_API_KEY>
```

### IAM policy bug hit
Initial policy used `arn:aws:bedrock:ap-south-1::foundation-model/*` but `global.anthropic.claude-sonnet-4-6` is an **inference profile**, not a foundation model. Its ARN is `arn:aws:bedrock:ap-south-1:ACCOUNT:inference-profile/global.anthropic.claude-sonnet-4-6`.

**Fix:** Updated `bedrock_invoke_policy.json` to `"Resource": "*"` and applied via `iam.put_role_policy()`.

### Markdown stripping fix
Claude returned the JSON wrapped in ` ```json ``` ` code fences. `json.loads()` failed on the fenced text and fell back to using the raw content as `ai_case_summary`. Added stripping logic to `handler.py`:
```python
if clean.startswith('```'):
    clean = clean.split('\n', 1)[-1]
    clean = clean.rsplit('```', 1)[0].strip()
```

---

## 7. Workflow Expression Fixes

Several workflows had invalid template expressions from the initial build that were never caught because those nodes hadn't been exercised. All fixed this session:

| Workflow | Node | Bad expression | Fixed to |
|---|---|---|---|
| `wf_field_collection` | Get Case for Collection | `{{ .query.loan_id }}` | `{{ $json.query.loan_id }}` |
| `wf_field_collection` | Mark COLLECTED | `{{ .receipt_number }}`, `{{ .item.json.loan_id }}` | `{{ $json.receipt_number }}`, `{{ $json.loan_id }}` |
| `wf_field_collection` | Send WhatsApp Receipt | `{{ .item.json.customer_whatsapp }}` etc. | `{{ $('Get Case for Collection').item.json.* }}` |
| `wf_field_collection` | Trigger Case Analysis | `$('Get Case Details').item.json.loan_id` (wrong path) | `$('Get Case for Collection').item.json.loan_id` |
| `wf_tele_rehab` | Write New NACH Details | `{{ .query.bank }}` etc. | `{{ $json.query.bank }}` etc. |
| `wf_next_cycle_monitor` | Set NEXT CYCLE | `{{ .loan_id }}` | `{{ $json.loan_id }}` |
| `wf_next_cycle_monitor` | Close Case | `AND case_status = 'NEXT_CYCLE'` (too strict) | `AND case_status IN ('NEXT_CYCLE', 'NACH_REREGISTERED')` |
| `wf_case_analysis` | Call AWS Bedrock Claude | `process.env.AWS_*` | `$env.AWS_*` |

---

## 8. What Was Verified This Session

| Step | Verified | Method |
|---|---|---|
| NACH bounce → BOUNCED | ✅ | curl → ngrok → wf_bounce_detection |
| Razorpay payment link created | ✅ | Real `rzp.io/...` link in SMS |
| Twilio SMS received on phone | ✅ | Physically received |
| `field-collected` → wf_case_analysis | ✅ | curl webhook (DB manually set to COLLECTED) |
| Lambda called, Bedrock responded | ✅ | `ai_resolution_path = NACH_REREGISTER` in DB |
| `ai_case_summary` clean (no markdown) | ✅ | After handler.py markdown strip fix |
| `emandate-submitted` → NACH_REREGISTERED | ✅ | curl webhook |
| `nach-success` → CLOSED | ✅ | case_status=CLOSED, risk_priority=NORMAL, delinquency_flag=false |

---

## 9. What Was NOT Verified (Still Needs Testing)

| Step | Status | What's needed |
|---|---|---|
| Voice bot call → REASON_DISCOVERED | ⏭ Not tested | Twilio outbound call → customer speaks → Sarvam AI transcribes → reason code extracted. Requires real phone call at 9 AM or manual trigger with bounce_date = yesterday |
| WhatsApp OCR → OCR_CONFIRMED | ⏭ Not tested | Send WhatsApp image to Twilio sandbox number → S3 upload → Rekognition → parse bank error. Requires WhatsApp sandbox opt-in |
| Supervisor SMS → approval click | ⏭ Partial | SMS is sent with approval URL, but approval webhook was never clicked from the actual SMS — simulated via curl only |
| Full uninterrupted 13-step chain | ⏭ Not run | Steps 1–4 (bounce), 5 (voice), 6 (OCR), 7–8 (field dispatch+collect), 9 (analysis), 10 (tele rehab), 11–13 (next cycle) all in one unbroken sequence |

---

## 10. Still Open (from open-decisions.md)

| # | Issue | Status |
|---|---|---|
| 4 | Field agent app backend | `POST http://field-agent-app-backend/api/dispatch` silently fails — no backend |
| 5 | Auto-chaining (2 gaps) | `wf_ocr_screenshot` → `wf_field_recommend` and `wf_tele_rehab` → `wf_next_cycle_monitor` still need manual curl |
| 8 | Sarvam AI E2E | Integrated and mock-tested; real Twilio call + STT never run end-to-end |

---

## 11. Commands Reference (this session's sequence)

```bash
# Git Bash — start services
docker compose up -d
ngrok http 5679   # separate window, keep open

# PowerShell — deploy Lambda (one-time)
python scripts/deploy_lambda.py

# Add CASE_ANALYSIS_API_URL + CASE_ANALYSIS_API_KEY to .env

# Git Bash
bash n8n/import.sh

# PowerShell
python scripts/setup_n8n.py       # creates credentials + sets n8n variables via DB fallback
python scripts/activate_workflows.py

# Restart n8n to pick up new $vars (after first variable insert)
docker compose restart n8n
```

**Reset demo case for fresh run:**
```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "
DELETE FROM case_state WHERE loan_id='LOAN-PK-2024-001';
INSERT INTO case_state (loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, case_status, current_phase)
SELECT loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, 'PRE_DUE', 1
FROM loan_accounts WHERE loan_id='LOAN-PK-2024-001';"
```

**E2E test curl sequence (steps tested this session):**
```bash
# 1. Bounce
curl -s -X POST "https://YOUR_NGROK/webhook/nach-bounce" \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","return_code":"RTRN-005","return_reason":"Account seized","amount":12400}'

# (Steps 2-4: voice bot, OCR, supervisor — skipped this session)

# 5. Field collected (force COLLECTED in DB first)
curl -s "https://YOUR_NGROK/webhook/field-collected?loan_id=LOAN-PK-2024-001"

# 6. E-mandate submitted
curl -s "https://YOUR_NGROK/webhook/emandate-submitted?loan_id=LOAN-PK-2024-001&bank=ICICI&account_last4=5678"

# 7. NACH success (close case)
curl -s -X POST "https://YOUR_NGROK/webhook/nach-success" \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","return_code":"SUCCESS","amount":12400}'
```
