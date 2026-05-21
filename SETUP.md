# Collections Orchestration — Setup Guide

This guide covers two scenarios:
- **First-time setup** — fresh machine, nothing configured yet
- **Returning session** — everything was set up before, just need to start services

Every remark, gotcha, and fix in this file comes from actual experience setting this up.
Read the notes — they will save you time.

---

## What You Need Before Starting

### Accounts & API Keys

| Service | Purpose | Where to get it | Free tier? |
|---|---|---|---|
| **Twilio** | SMS + Voice calls | [console.twilio.com](https://console.twilio.com) | ✅ $15 trial credit |
| **Sarvam AI** | Voice speech-to-text | [dashboard.sarvam.ai](https://dashboard.sarvam.ai) | ✅ Free tier |
| **AWS** | S3 + Rekognition OCR + Bedrock Claude | [aws.amazon.com](https://aws.amazon.com) | ⚠️ Pay-as-you-go |
| **ngrok** | Expose local n8n to internet for webhooks | [dashboard.ngrok.com](https://dashboard.ngrok.com) | ✅ Free tier |
| **Razorpay** | Payment links | [razorpay.com](https://razorpay.com) | ✅ Test mode (no KYC needed) |

### Software Required

| Tool | Install | Used for |
|---|---|---|
| Docker Desktop | [docker.com/get-started](https://www.docker.com/get-started) | Runs n8n + PostgreSQL |
| Python 3.x | [python.org](https://python.org) | Setup scripts |
| ngrok | [ngrok.com/download](https://ngrok.com/download) | Webhook tunnel |
| Git Bash | Comes with Git for Windows | Running `.sh` scripts |

Install the one Python dependency needed for AWS setup (PowerShell):

```
pip install boto3
```

> **Why only boto3?** All other scripts (`setup_n8n.py`, `fix_workflow_ids.py`,
> `activate_workflows.py`, `delete_all_workflows.py`) use only Python stdlib — no pip needed.

---

## First-Time Setup

### Step 1 — Clone the repo

```bash
# Git Bash
git clone <repo-url>
cd collection-orchestration-n8n
```

---

### Step 2 — Create your `.env` file

```bash
# Git Bash
cp .env.example .env
```

Open `.env` and fill in every field:

```env
# Postgres — keep these defaults, they match docker-compose exactly
POSTGRES_USER=n8n
POSTGRES_PASSWORD=<N8N_OWNER_PASSWORD>

# n8n encryption key — generate with:
# PowerShell: python -c "import secrets; print(secrets.token_hex(32))"
N8N_ENCRYPTION_KEY=<paste-generated-hex>

# ngrok URL — leave blank for now, fill in after Step 5
WEBHOOK_URL=https://your-ngrok-url.ngrok-free.app

# n8n API key — leave blank for now, fill in after Step 4
N8N_API_KEY=

# Twilio — from console.twilio.com → Account Info (top-left panel)
# TWILIO_PHONE_NUMBER = the number Twilio GAVE YOU (the FROM/sender number)
# It is NOT your personal number. Your personal number is the recipient (TO).
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_PHONE_NUMBER=+1xxxxxxxxxx

# Sarvam AI — from dashboard.sarvam.ai
SARVAM_API_KEY=sk_xxxxxxxxxxxxxxxxxxxxxxxx

# AWS — IAM user credentials
# Note: use REGION not AWS_REGION (AWS_REGION is reserved in Lambda)
REGION=ap-south-1
AWS_ACCOUNT_ID=xxxxxxxxxxxx
AWS_ACCESS_KEY_ID=AKIAxxxxxxxxxxxxxxxx
AWS_SECRET_ACCESS_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# Razorpay — test mode keys (Dashboard → Settings → API Keys → Generate Test Key)
# Test mode (rzp_test_*) works immediately after signup, no KYC required
RAZORPAY_KEY_ID=rzp_test_xxxxxxxxxxxxxxxx
RAZORPAY_KEY_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx

# Demo customer — all SMS/voice/WhatsApp goes to this number
DEMO_CUSTOMER_PHONE=+91xxxxxxxxxx

# Lambda case analysis proxy — filled in after running deploy_lambda.py (Step 6.5)
CASE_ANALYSIS_API_URL=
CASE_ANALYSIS_API_KEY=
```

> **Twilio number clarification:** `TWILIO_PHONE_NUMBER` is your Twilio-assigned number
> (e.g. `+15550000000`) — the sender for all outbound SMS and voice calls.
> Your personal phone is the recipient — it is set separately in the DB seed data.

---

### Step 3 — Start Docker

```bash
# Git Bash
docker compose up -d
```

Wait ~30 seconds. Verify all three containers are up:

```bash
docker ps --filter "name=collection-orchestration-n8n" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

Expected output:
```
collection-orchestration-n8n-n8n-1        Up    0.0.0.0:5679->5678/tcp
collection-orchestration-n8n-postgres-1   Up    0.0.0.0:5433->5432/tcp
collection-orchestration-n8n-pgadmin-1    Up    0.0.0.0:5050->80/tcp
```

**Service URLs:**
- n8n UI: http://localhost:5679
- pgAdmin: http://localhost:5050 (email: `admin@collections.local`, password: `admin`)

> **Why ports 5679 and 5433 (not 5678/5432)?**
> The default ports 5678 and 5432 were already used by other services on this machine.
> The docker-compose.yml was updated to use 5679 and 5433 to avoid conflicts.

> **`docker compose restart` does NOT pick up docker-compose.yml changes** (new env vars, port changes, volume mounts). Always use `docker compose up -d` after editing the compose file — it recreates only the changed containers:
> ```bash
> docker compose up -d
> ```

---

### Step 4 — Create n8n account and API key

1. Open http://localhost:5679
2. Sign up with any email/password (local only, not sent anywhere)
3. Go to **Settings → API → Create API key**
4. Copy the key and paste it into `.env` as `N8N_API_KEY=<key>`

> **Important:** Do this before running any Python scripts — they all need `N8N_API_KEY`.

---

### Step 5 — Start ngrok

Open a **separate Git Bash window** and keep it running the entire session:

```bash
ngrok http 5679
```

Copy the **Forwarding URL** (e.g. `https://abc123.ngrok-free.app`) and do both:
1. Paste into `.env` as `WEBHOOK_URL=<url>`
2. In n8n UI → **Settings → Variables** → set `WEBHOOK_URL` to the same URL

> **Free plan gives a new URL every restart.** You must update both places on each session.

> **Corporate network TLS error:**
> If you see `tls: failed to verify certificate: x509: certificate signed by unknown authority`,
> your corporate proxy is intercepting ngrok's connection.
>
> Edit `C:\Users\<you>\AppData\Local\ngrok\ngrok.yml`:
> ```yaml
> version: "3"
> agent:
>     authtoken: <your-token>
>     root_cas: host
> ```
>
> Things that do NOT work in ngrok 3.36.x:
> - `ngrok config edit` — fails with exit 126 in Git Bash → edit the file directly
> - `--root-cas` flag — not a valid CLI flag in this version
> - `skip_tls_verify: true` under `agent:` — not a valid field in v3 schema
>
> If `root_cas: host` still doesn't work, use a personal hotspot instead.

---

### Step 6 — Set up AWS resources

Creates the S3 bucket for OCR screenshots and verifies Bedrock model access.

```
PowerShell: python scripts/setup_aws.py
```

Note the bucket name printed at the end (e.g. `your-collections-bucket`).
This bucket name is already hardcoded in `wf_ocr_screenshot` — no manual update needed if
your account ID matches `AWS_ACCOUNT_ID` in `.env`.

> **Bedrock model:** We use `global.anthropic.claude-sonnet-4-6` (global inference profile).
> If the script warns about Bedrock access, enable it manually:
> AWS Console → Bedrock → Model access → ap-south-1 → enable `global.anthropic.claude-sonnet-4-6`

> **Why Rekognition instead of Textract?**
> AWS Textract `DetectDocumentText` is not available in `ap-south-1`.
> We replaced it with AWS Rekognition `DetectText` which IS available and works
> for screenshot OCR (reading bank error messages).

---

### Step 6.5 — Deploy case analysis Lambda

```
PowerShell: python scripts/deploy_lambda.py
```

The script creates the IAM role, Lambda function, API Gateway, usage plan, and API key in one shot. Example output:
```
+ IAM role created: case-analysis-bedrock-role
+ Lambda created: case-analysis-bedrock
+ API Gateway created: collections-api
+ Deployed to stage: prod
+ API key created

CASE_ANALYSIS_API_URL=https://xxxx.execute-api.ap-south-1.amazonaws.com/prod/analyze
CASE_ANALYSIS_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

Copy both values into `.env`. Then run `setup_n8n.py` (Step 8) — it will set `CASE_ANALYSIS_API_URL` as an n8n variable automatically via the DB fallback.

> **Bedrock IAM policy note:** The model `global.anthropic.claude-sonnet-4-6` is a **global inference profile**, not a foundation model. Its ARN doesn't match `arn:aws:bedrock:ap-south-1::foundation-model/*`. The `bedrock_invoke_policy.json` uses `"Resource": "*"` to cover inference profiles — this is correct and intentional.

---

### Step 7 — Import workflows

```bash
# Git Bash
bash n8n/import.sh
```

Expected: all 11 workflows show `CREATED (200)`.

> **How `import.sh` works:**
> - Fetches the list of existing workflows from n8n first
> - If a workflow with the same name exists → **UPDATE** (`PUT`)
> - If it doesn't exist → **CREATE** (`POST`)
> - Uses Python (not `jq`) for JSON processing — `jq` is not available in Git Bash on Windows
> - Uses local temp files (`.n8n_tmp_*.json`) instead of `/tmp/` — Windows Python can't access `/tmp/`
> - All file reads/writes use `encoding='utf-8'` — Windows defaults to cp1252 which breaks
>   JSON files containing em-dashes and other Unicode characters (e.g. `Orchestrator — Collections`)

> **Saw duplicates instead of updates?** This happens if the name-matching failed.
> Fix: delete all workflows and re-import fresh (see Troubleshooting section).

---

### Step 8 — Create credentials and wire workflows

```
PowerShell: python scripts/setup_n8n.py
```

This script runs 3 steps:

**Step 1 — n8n Variables** (community edition blocks the API — script falls back to DB):

The `/api/v1/variables` endpoint returns HTTP 403 on community edition. The script detects this and falls back to a direct `INSERT` into n8n's PostgreSQL `variables` table. You will see:
```
⚠️  Variables API blocked (HTTP 403) — falling back to DB insert
✓  Variable WEBHOOK_URL set via DB
✓  Variable CASE_ANALYSIS_API_URL set via DB
```
This is expected and correct. After the script runs, restart n8n once so it picks up the new variables:
```bash
# Git Bash
docker compose restart n8n
```

**Step 2 — Create credentials:**
Creates credentials in n8n from your `.env` values. Expected result:
```
✓  Collections Postgres — created / already exists
✓  Collections Twilio — created / already exists
✓  Voice Bot API (Sarvam AI) — created / already exists
✓  Collections AWS — created / already exists
✓  Collections Razorpay — created / already exists
✓  Case Analysis API Key — created / already exists
```

> **If credentials fail with schema validation errors (HTTP 400):**
> The n8n public API is strict about credential data fields. Some credential types
> require fields we don't send (e.g. Postgres needs SSH fields, Twilio needs apiKeySid,
> AWS needs sessionToken). Only `Voice Bot API (Sarvam AI)` (httpHeaderAuth type) reliably
> creates via API.
>
> **Fix: Create the failing ones manually in n8n UI → Settings → Credentials:**
>
> | Credential name | Type | Key fields |
> |---|---|---|
> | `Collections Postgres` | Postgres | Host: `postgres`, Port: `5432`, DB: `n8n`, User/Pass from `.env`, SSL: disable |
> | `Collections Twilio` | Twilio API | Account SID + Auth Token from `.env` |
> | `Voice Bot API (Sarvam AI)` | Header Auth | Header name: `api-subscription-key`, Value: your Sarvam key |
> | `Collections AWS` | AWS | Access Key ID + Secret from `.env`, Region: `ap-south-1`, IAM User (not Assume Role) |
>
> Names must match **exactly** (including capitalisation) — `setup_n8n.py` matches by name.
> After creating manually, re-run `setup_n8n.py` to wire them to workflow nodes.

**Step 3 — Wire credentials:**
Patches every credential ID into every workflow node that references it.
Expected: all workflows show `✓ Patched: <node name>` or `→ No changes needed`.

---

### Step 9 — Fix workflow cross-references

After every fresh import, workflow IDs change. Execute Workflow nodes in the JSON files
still hold the old IDs and will fail activation with:
```
"references workflow XYZ which is not published"
```

Fix it automatically:

```
PowerShell: python scripts/fix_workflow_ids.py
```

This script:
1. Fetches current name→ID mapping from n8n
2. Scans all workflow JSON files for `executeWorkflow` nodes
3. Resolves target workflow by node name (e.g. `"Call wf_case_analysis"` → `wf_case_analysis`)
4. Updates the `workflowId.value` in the JSON files

Then re-import to push the fixed IDs into n8n:

```bash
# Git Bash
bash n8n/import.sh
```

Expected: all 11 show `UPDATED (200)` (not CREATED, since they already exist).

---

### Step 10 — Activate all workflows

```
PowerShell: python scripts/activate_workflows.py
```

Expected: all 11 show `✓`.

> **In n8n 2.x, "Activate" = "Publish".** There is no toggle switch on the workflow list.
> You must click **Publish** in the workflow editor, or use the API (which this script does).
> The API endpoint is `POST /api/v1/workflows/{id}/activate`.

> **Activation ORDER is critical.** Sub-workflows must be published before any workflow
> that calls them. The script handles this automatically with this order:
> ```
> 1. wf_pre_due_sms         (no deps)
> 2. wf_pre_due_voice        (no deps)
> 3. wf_bounce_detection     (no deps)
> 4. wf_voice_bot_bounce     (no deps)
> 5. wf_ocr_screenshot       (no deps)
> 6. wf_next_cycle_monitor   (no deps)
> 7. wf_tele_rehab           (no deps)
> 8. wf_case_analysis        → calls wf_tele_rehab
> 9. wf_field_collection     → calls wf_case_analysis
> 10. wf_field_recommend     → calls wf_field_collection
> 11. Orchestrator           → calls everything above
> ```
> If you activate in the wrong order you get:
> `"Cannot publish workflow: Node X references workflow Y which is not published"`

> **Re-wiring credentials after activation?** Run `setup_n8n.py` after any re-import.
> Activation does not affect credential wiring — but a fresh import resets node credential IDs.

---

### Step 11 — Seed the demo data

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "
INSERT INTO case_state (loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, case_status, current_phase)
SELECT loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, 'PRE_DUE', 1
FROM loan_accounts WHERE loan_id='LOAN-PK-2024-001'
ON CONFLICT DO NOTHING;"
```

**Setup complete.** Proceed to the End-to-End Test section in `todo.md`.

---

## Returning Session (Quick Start)

Everything was set up before. You just need to restart services.

### Step 1 — Start Docker

```bash
# Git Bash
docker compose up -d
```

Wait ~20 seconds, then verify:

```bash
docker ps --filter "name=collection-orchestration-n8n" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

> **Containers on wrong ports?** If n8n is running on 5678 instead of 5679, the containers
> were created before the port change in docker-compose.yml. Recreate them:
> ```bash
> docker compose down && docker compose up -d
> ```

---

### Step 2 — Start ngrok

In a **separate Git Bash window** (keep open all session):

```bash
ngrok http 5679
```

Copy the new Forwarding URL and update **both** places:
- `.env` → `WEBHOOK_URL=<new-url>`
- n8n UI → **Settings → Variables → WEBHOOK_URL** → paste new URL

> ngrok free plan generates a new URL on every restart. Both places must match.

---

### Step 3 — Re-import workflows (only if JSONs changed)

Skip this step if no workflow JSON files were edited since last session.

If files changed, run the full update sequence:

```bash
# Git Bash
bash n8n/import.sh
```
```
PowerShell: python scripts/fix_workflow_ids.py
```
```bash
bash n8n/import.sh
```
```
PowerShell: python scripts/setup_n8n.py
```
```
PowerShell: python scripts/activate_workflows.py
```

> **Why import twice?** First import creates/updates the workflows (with stale IDs in Execute
> Workflow nodes). `fix_workflow_ids.py` then updates the JSON files with correct new IDs.
> Second import pushes those corrected IDs into n8n.

---

### Step 4 — Verify workflows are active

Open http://localhost:5679 → Workflows. All 11 should show as **Active**.

If any are inactive:

```
PowerShell: python scripts/activate_workflows.py
```

---

### Step 5 — Reset demo case (optional)

For a fresh end-to-end test:

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "
DELETE FROM case_state WHERE loan_id='LOAN-PK-2024-001';
INSERT INTO case_state (loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, case_status, current_phase)
SELECT loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, 'PRE_DUE', 1
FROM loan_accounts WHERE loan_id='LOAN-PK-2024-001';"
```

---

## Complete Clean-Slate Sequence

When things are badly broken (duplicate workflows, wrong IDs, stale credentials) — do this
full reset in order:

```
PowerShell: python scripts/delete_all_workflows.py
```
```bash
# Git Bash
bash n8n/import.sh
```
```
PowerShell: python scripts/fix_workflow_ids.py
```
```bash
bash n8n/import.sh
```
```
PowerShell: python scripts/setup_n8n.py
```
```
PowerShell: python scripts/activate_workflows.py
```

---

## Script Reference

| Script | Run in | What it does | Notes |
|---|---|---|---|
| `bash n8n/import.sh` | Git Bash | Upserts all 11 workflows by name | Uses Python not jq; UTF-8 safe |
| `python scripts/setup_n8n.py` | PowerShell | Creates credentials + wires to nodes | Step 1 warning is expected |
| `python scripts/fix_workflow_ids.py` | PowerShell | Updates Execute Workflow node IDs | Must run after every fresh import |
| `python scripts/activate_workflows.py` | PowerShell | Publishes all workflows in dependency order | n8n 2.x: Publish = Activate |
| `python scripts/setup_aws.py` | PowerShell | Creates S3 bucket + checks Bedrock | Requires `pip install boto3` |
| `python scripts/deploy_lambda.py` | PowerShell | IAM + Lambda + API Gateway + Bedrock prompts (case-analysis + voice-analysis) | Run once; prints all ARNs and URLs |
| `python scripts/check_lambda_logs.py` | PowerShell | Fetches recent CloudWatch logs for `case-analysis-bedrock` | Useful for debugging S3 upload / Bedrock errors |
| `python scripts/delete_all_workflows.py` | PowerShell | Deletes all workflows via API | Use when UI only shows Archive |

---

## Port Reference

| Service | URL | Notes |
|---|---|---|
| n8n | http://localhost:5679 | Was 5678 — changed due to port conflict |
| PostgreSQL | localhost:5433 | Was 5432 — changed due to port conflict |
| pgAdmin | http://localhost:5050 | DB browser |
| ngrok inspector | http://localhost:4040 | View live webhook requests |

---

## What's Real vs Mocked

| Component | Status | Notes |
|---|---|---|
| PostgreSQL state machine | ✅ Real | All 13 steps tracked in DB |
| Twilio SMS | ✅ Real | Bounce alerts, supervisor SMS, tele briefs |
| Twilio voice calls | ✅ Real | Outbound calls → Twilio records → Sarvam AI transcribes |
| AWS S3 upload | ✅ Real | Bucket: `your-collections-bucket` |
| AWS Rekognition OCR | ✅ Real | Replaced Textract (not available in ap-south-1) |
| AWS Bedrock Claude | ✅ Real | `global.anthropic.claude-sonnet-4-6` via Lambda proxy (`case-analysis-bedrock`) — no SigV4 in n8n |
| Sarvam AI voice STT | ✅ Real | Saaras v3 — mock bypass available via `"RecordingUrl":"mock"` in curl |
| Razorpay payment links | ✅ Real | Test mode keys (`rzp_test_*`) — real `rzp.io/...` link confirmed via Twilio SMS |
| Field agent app | ❌ Stub | `POST http://field-agent-app-backend/api/dispatch` silently fails (no backend) |
| Supervisor Wait node | ❌ Removed | n8n 2.20.6 bug with webhook-waiting URLs in sub-workflows |
| WhatsApp receipts | ⚠️ Partial | Twilio WhatsApp sandbox — recipient must opt-in by messaging sandbox number first |

---

## Known Gotchas (Learned the Hard Way)

| Gotcha | What happens | Fix |
|---|---|---|
| `import.sh` always creates duplicates | Name-matching fails due to shell interpolation of JSON with special chars (em-dash in `Orchestrator — Collections`) | Script now uses temp files — fixed |
| n8n UI has no Delete button for workflows | Only shows "Archive" | Use `python scripts/delete_all_workflows.py` |
| n8n 2.x has no toggle/active switch | Workflows have a "Publish" button instead | Use `python scripts/activate_workflows.py` |
| Activation fails with "not published" error | Execute Workflow nodes have stale IDs from previous import | Run `fix_workflow_ids.py` → `import.sh` → `activate_workflows.py` |
| `setup_n8n.py` Step 1 uses DB fallback | n8n Variables API returns HTTP 403 on community edition | Script auto-falls back to direct Postgres INSERT — restart n8n after first run |
| Credential API creation fails with HTTP 400 | n8n schema validation requires more fields than we send | Create Postgres, Twilio, AWS credentials manually in n8n UI |
| ngrok URL changes every restart | Free plan, no fixed URL | Update `WEBHOOK_URL` in both `.env` and n8n Settings → Variables |
| `ngrok config edit` fails in Git Bash | Exit 126 — Git Bash can't launch Notepad via the command | Edit `%APPDATA%\Local\ngrok\ngrok.yml` directly |
| `jq` not found in Git Bash | `jq` is not installed on Windows | `import.sh` now uses Python instead |
| Python uses cp1252 encoding on Windows | UnicodeDecodeError on JSON files with em-dashes | All scripts now use `encoding='utf-8'` explicitly |
| `/tmp/` paths don't work with Windows Python | FileNotFoundError | Scripts now use local `.n8n_tmp_*` files instead |
| Bedrock SigV4 service name bug | n8n HTTP Request signed as `bedrock-runtime`, AWS expected `bedrock` | Replaced Code node with Lambda proxy — no SigV4 in n8n at all |
| AWS Textract not in ap-south-1 | UnknownOperationException | Replaced with AWS Rekognition `DetectText` |
| Razorpay `httpBasicAuth` credential doesn't apply auth header | n8n predefined credential type doesn't attach Authorization in HTTP Request nodes | Use Code node with manual `Buffer.from(key+':'+secret).toString('base64')` |
| `require('https')` blocked in n8n Code node | Sandbox blocks Node built-ins by default | Add `NODE_FUNCTION_ALLOW_BUILTIN=https,crypto` to docker-compose n8n env |
| `process.env` blocked in Code node | n8n sandbox blocks direct env access | Use `$env.VAR_NAME` instead — but the var must also be in docker-compose env block |
| `$env.VAR` only works if var is in docker-compose | n8n doesn't expose all env vars — only those explicitly declared | Add `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `TWILIO_PHONE_NUMBER` to docker-compose env block |
| Razorpay `reference_id` must be unique | API returns 400 if same `reference_id` reused | Append `Date.now()` timestamp: `loan_id + '-' + Date.now()` |
| Bedrock returns JSON wrapped in markdown fences | Claude wraps responses in ` ```json ``` ` — `json.loads()` fails | Lambda `handler.py` strips fences before parsing |
| TwiML webhook must be POST not GET | Twilio trial account POSTs to TwiML URL after recipient presses key — GET returns 404 → "application error" | Set `httpMethod: "POST"` on all TwiML webhook nodes |
| Twilio "application error" after recording | `<Record action>` fires before recording is available — download returns empty | Use `recordingStatusCallback` on `<Record>` verb (fires when ready); `action` just hangs up |
| `sendBinaryData: true` sends raw body not multipart field | n8n HTTP Request sends binary as raw body, not as a named form field | Use Code node with manual multipart construction + `this.helpers.getBinaryDataBuffer()` |
| `formBinaryData` parameterType not supported | n8n 2.20.6 doesn't support `parameterType: formBinaryData` in bodyParameters | Use Code node approach above |
| Twilio `RecordingUrl` has no `.mp3` extension | `urllib.request` gets a redirect/HTML — audio download fails | Append `.mp3` to the URL before downloading |
| Lambda missing `s3:PutObject` IAM permission | `AccessDenied` when writing to S3 — fails silently in handler | Add `s3:PutObject` to `bedrock_invoke_policy.json` and redeploy |
| Single quotes in AI output break SQL templates | Claude explanations contain apostrophes like `'seized'` — breaks `{{ $json.field }}` interpolation | Add `Sanitize for SQL` Code node (`v => v.replace(/'/g, "''")`) before every Postgres write |
| Call-level recording captures IVR + customer | `RecordingStatusCallback` on the call records everything including the bot's voice — confuses Claude | Use `recordingStatusCallback` on `<Record>` verb instead (customer-only audio) |
| Polly.Aditi requires paid Twilio account | Trial accounts only support Alice/man/woman | Use `voice="alice"` with `E M I` spacing for letter-by-letter pronunciation |
| `docker compose restart` doesn't pick up new env vars | Restart reuses container config — new vars in docker-compose.yml are ignored | Always use `docker compose up -d` after editing docker-compose.yml |

---

## Troubleshooting

### Workflow activation fails — "references workflow X which is not published"

```
PowerShell: python scripts/fix_workflow_ids.py
```
```bash
bash n8n/import.sh
```
```
PowerShell: python scripts/activate_workflows.py
```

---

### Duplicate workflows in n8n

```
PowerShell: python scripts/delete_all_workflows.py
```

Then run the complete clean-slate sequence above.

---

### n8n won't start / port conflict

```bash
# Git Bash
netstat -ano | grep 5679
```

If occupied, stop the process or change ports in `docker-compose.yml`.
After changing ports, fully recreate containers:
```bash
docker compose down && docker compose up -d
```

---

### ngrok TLS error on corporate network

Edit `C:\Users\<you>\AppData\Local\ngrok\ngrok.yml`:

```yaml
version: "3"
agent:
    authtoken: <your-token>
    root_cas: host
```

If `root_cas: host` still fails, use a personal mobile hotspot instead.

---

### Check current case state

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "
SELECT loan_id, case_status, risk_priority, delinquency_flag,
       reason_code, ocr_bank_detected, field_agent_name,
       field_receipt_number, ai_resolution_path,
       new_nach_bank, new_nach_account_last4,
       next_cycle_nach_result, case_closed_at
FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
```
