# Collections Orchestration — Workflows Implementation Plan (Plan 2 of 2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build all 11 n8n workflows (10 sub-workflows + 1 Orchestrator) that implement the full Prem Kumar collections journey — Pre-Due reminders through NACH rehabilitation and next-cycle verification.

**Architecture:** Each workflow is created in the n8n UI, exported as JSON, and committed to `n8n/workflows/`. The Orchestrator reads `case_status` from Postgres and routes events to sub-workflows via Execute Workflow nodes. All external API calls use n8n's HTTP Request node with credentials stored in n8n's encrypted credential store.

**Tech Stack:** n8n 2.20.6, PostgreSQL 16, Twilio (SMS/WhatsApp), Amazon Connect (outbound calls + recording), Sarvam AI Saaras v3 (STT transcription), AWS Textract (OCR), AWS Bedrock Claude (AI analysis), Razorpay (payment links)

> **Prerequisites:** Plan 1 complete — n8n running at `http://localhost:5678`, all 5 credentials configured, `case_state` + stub tables seeded, ngrok tunnel active.

---

## File Structure

```
n8n/
├── workflows/
│   ├── 00_orchestrator.json           Orchestrator — routes all events to sub-workflows
│   ├── 01_wf_pre_due_sms.json         Pre-due SMS reminders (T-10, T-1)
│   ├── 02_wf_pre_due_voice.json       Pre-due voice confirmation call (T-5)
│   ├── 03_wf_bounce_detection.json    NACH bounce → parallel Risk + Engagement fan-out
│   ├── 04_wf_voice_bot_bounce.json    Post-bounce call → reason discovery + payment link
│   ├── 05_wf_ocr_screenshot.json      WhatsApp screenshot → AWS Textract → evidence
│   ├── 06_wf_field_recommend.json     Geo-match → supervisor recommendation → Wait node
│   ├── 07_wf_field_collection.json    Dispatch → cash collected → WhatsApp receipt
│   ├── 08_wf_case_analysis.json       AWS Bedrock case analysis → rehab allocation
│   ├── 09_wf_tele_rehab.json          Tele brief → e-mandate Wait → update case
│   └── 10_wf_next_cycle_monitor.json  Next cycle: call + reminder + NACH success
└── import.sh                          Re-import all workflows on fresh n8n instance
```

---

## Voice Bot Architecture Note

Sarvam AI provides STT only — not outbound call placement. Amazon Connect handles the actual call. The full stack:

```
n8n → Amazon Connect API (initiates outbound call)
     → Connect Contact Flow runs (script, records call to S3)
     → Call ends → Lambda POSTs to n8n webhook with S3 recording path
n8n → downloads recording from S3 → Sarvam AI /speech-to-text (Saaras v3)
     → transcript → reason code extraction → case_state update
```

All voice bot n8n nodes are tagged `# SWAPPABLE: voice provider` in their description fields.

**No new credential needed** — Amazon Connect uses the existing `Collections AWS` credential (AWS Signature V4). You will need to configure Connect itself in AWS console (see Task 0 below).

## Task 0: Amazon Connect one-time setup (manual, AWS console)

Do this before building any voice workflow. Takes ~30 minutes.

- [ ] **Step 1: Create Amazon Connect instance**

AWS Console → Amazon Connect → Create instance
- Identity management: Store in Amazon Connect
- Instance alias: `collections` (or similar)
- Enable inbound + outbound calls
- Enable call recording → S3 bucket: use your existing bucket under prefix `connect-recordings/`

- [ ] **Step 2: Claim an Indian phone number**

In Connect console → Phone numbers → Claim a number
- Country: India (+91)
- Type: DID (Direct Inward Dialing)
- Assign to: Default contact flow for now

Note the phone number — this is the `SourcePhoneNumber` for all outbound calls.

- [ ] **Step 3: Create a Contact Flow for outbound calls**

Connect console → Contact flows → Create contact flow → name it `Collections Outbound`

Add these blocks in order:
1. **Set recording behavior** — record from agent and customer
2. **Play prompt** — "Hello, this is a call from the Collections Team regarding your loan account."
3. **Get customer input** — ask the customer to speak (captures their response)
4. **Invoke AWS Lambda** — call a Lambda function that POSTs to n8n (see Step 4)
5. **Disconnect**

Note the Contact Flow ID from the ARN: `arn:aws:connect:region:account:instance/INSTANCE_ID/contact-flow/FLOW_ID`

- [ ] **Step 4: Create Lambda to webhook n8n**

Create a Lambda function `connect-to-n8n` in the same AWS region:

```python
import json
import urllib.request

N8N_WEBHOOK_URL = "https://your-ngrok-url/webhook/voice-outcome"

def lambda_handler(event, context):
    contact_id = event.get("ContactId")
    attributes = event.get("Details", {}).get("ContactData", {}).get("Attributes", {})
    recording_s3_key = f"connect-recordings/{contact_id}_call_recording.wav"
    
    payload = {
        "contact_id": contact_id,
        "loan_id": attributes.get("loan_id"),
        "call_type": attributes.get("call_type"),
        "recording_s3_key": recording_s3_key
    }
    
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        N8N_WEBHOOK_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    urllib.request.urlopen(req, timeout=5)
    return {"statusCode": 200}
```

Deploy this Lambda and add it to the Contact Flow's "Invoke AWS Lambda" block.

- [ ] **Step 5: Note your Connect instance details**

Save these — they go into n8n HTTP Request nodes:
```
CONNECT_INSTANCE_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
CONNECT_CONTACT_FLOW_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
CONNECT_SOURCE_PHONE=+911234567890
CONNECT_REGION=ap-south-1
```

Add them to `.env` (and `.env.example` with placeholder values):
```
CONNECT_INSTANCE_ID=your-connect-instance-id
CONNECT_CONTACT_FLOW_ID=your-contact-flow-id
CONNECT_SOURCE_PHONE=+91xxxxxxxxxx
```

---

## How to Export a Workflow from n8n

After building each workflow in the n8n UI:
1. Open the workflow
2. Click the **⋮** (three dots) menu top right → **Download**
3. Save the JSON to `n8n/workflows/<filename>.json`
4. Commit with `git add n8n/workflows/<file>.json && git commit -m "feat: add <workflow name>"`

---

## Task 1: Folder structure + import script

**Files:**
- Create: `n8n/workflows/` directory
- Create: `n8n/import.sh`

- [ ] **Step 1: Create directory**

```
WSL: mkdir -p n8n/workflows
```

- [ ] **Step 2: Write `n8n/import.sh`**

```bash
#!/bin/bash
# Import all n8n workflows from n8n/workflows/ via n8n REST API
# Run this on a fresh n8n instance to restore all workflows
# Usage: bash n8n/import.sh

set -e

N8N_URL="http://localhost:5678"
ENV_FILE=".env"

if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: .env file not found. Run from repo root."
  exit 1
fi

N8N_API_KEY=$(grep '^N8N_API_KEY=' "$ENV_FILE" | cut -d'=' -f2)

if [ -z "$N8N_API_KEY" ] || [ "$N8N_API_KEY" = "replace_after_n8n_first_login" ]; then
  echo "ERROR: N8N_API_KEY not set in .env"
  exit 1
fi

echo "Importing workflows from n8n/workflows/ ..."

for file in n8n/workflows/*.json; do
  name=$(basename "$file" .json)
  echo -n "  → $name ... "
  response=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
    "$N8N_URL/api/v1/workflows" \
    -H "X-N8N-API-KEY: $N8N_API_KEY" \
    -H "Content-Type: application/json" \
    -d @"$file")
  if [ "$response" = "200" ] || [ "$response" = "201" ]; then
    echo "OK ($response)"
  else
    echo "FAILED (HTTP $response)"
  fi
done

echo "Done."
```

- [ ] **Step 3: Make executable and commit**

```
WSL: chmod +x n8n/import.sh
Git Bash: git add n8n/import.sh n8n/workflows/.gitkeep
Git Bash: git commit -m "feat: add n8n workflows directory and import script"
```

> Note: `.gitkeep` keeps the empty directory tracked before workflows are added.

---

## Task 2: wf_pre_due_sms — Pre-due SMS reminders

**Files:**
- Create: `n8n/workflows/01_wf_pre_due_sms.json` (exported from n8n UI)

This workflow sends routine EMI reminder SMS at T-10 and T-1 before due date.

**Node sequence:**

```
Schedule Trigger → Postgres (read loan) → Code (build SMS text) → HTTP Request (Twilio SMS)
                                        → Postgres (update case_status = PRE_DUE if new)
```

- [ ] **Step 1: Create workflow in n8n UI**

Open `http://localhost:5678` → New Workflow → name it `wf_pre_due_sms`

- [ ] **Step 2: Add Schedule Trigger node**

- Node type: `Schedule`
- Trigger interval: `Custom (Cron)`
- Cron expression: `0 8 * * *` (runs daily at 8 AM — check loan calendar each day)
- Name the node: `Daily EMI Check`

- [ ] **Step 3: Add Postgres node — read due loans**

- Node type: `Postgres`
- Credential: `Collections Postgres`
- Operation: `Execute Query`
- Query:
```sql
SELECT l.loan_id, l.customer_name, l.customer_phone, l.emi_amount, l.emi_due_date,
       COALESCE(c.case_status, 'NEW') as case_status
FROM loan_accounts l
LEFT JOIN case_state c ON c.loan_id = l.loan_id
  AND c.case_status NOT IN ('COLLECTED','CLOSED')
WHERE l.emi_due_date - CURRENT_DATE IN (10, 1)
  AND COALESCE(c.case_status, 'NEW') IN ('PRE_DUE','NEW');
```
- Name the node: `Get Due Loans`

- [ ] **Step 4: Add Code node — build SMS body**

- Node type: `Code`
- Language: `JavaScript`
- Code:
```javascript
const items = $input.all();
return items.map(item => {
  const loan = item.json;
  const daysUntilDue = Math.round(
    (new Date(loan.emi_due_date) - new Date()) / (1000 * 60 * 60 * 24)
  );

  let body;
  if (daysUntilDue >= 9) {
    body = `Dear ${loan.customer_name}, your EMI of ₹${loan.emi_amount} is due on ${loan.emi_due_date}. Please ensure sufficient balance in your linked account. — Collections Team`;
  } else {
    body = `Reminder: Your EMI of ₹${loan.emi_amount} will be auto-debited tomorrow (${loan.emi_due_date}). Please ensure your account has sufficient balance. — Collections Team`;
  }

  return {
    json: {
      loan_id: loan.loan_id,
      to: loan.customer_phone,
      body
    }
  };
});
```
- Name the node: `Build SMS Text`

- [ ] **Step 5: Add HTTP Request node — Twilio SMS**

- Node type: `HTTP Request`
- Method: `POST`
- URL: `https://api.twilio.com/2010-04-01/Accounts/{{ $credentials.accountSid }}/Messages.json`

> Note: In n8n, use the Twilio node instead of HTTP Request for cleaner auth. Node type: `Twilio` → operation `Send SMS`.
> - From: your Twilio number (e.g. `+1234567890`)
> - To: `={{ $json.to }}`
> - Message: `={{ $json.body }}`
> - Credential: `Collections Twilio`

- Name the node: `Send SMS via Twilio`

- [ ] **Step 6: Add Postgres node — upsert case record**

- Node type: `Postgres`
- Operation: `Execute Query`
- Query:
```sql
INSERT INTO case_state (loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, case_status, current_phase)
SELECT loan_id, customer_name, customer_phone, customer_whatsapp, emi_amount, emi_due_date, 'PRE_DUE', 1
FROM loan_accounts WHERE loan_id = '{{ $json.loan_id }}'
ON CONFLICT (loan_id, emi_due_date) DO UPDATE SET case_status = 'PRE_DUE', updated_at = now();
```
- Name the node: `Upsert Case State`

- [ ] **Step 7: Connect nodes**

`Daily EMI Check` → `Get Due Loans` → `Build SMS Text` → `Send SMS via Twilio` → `Upsert Case State`

- [ ] **Step 8: Test the workflow**

In n8n UI: click `Test workflow` button.

Check DBeaver: `SELECT loan_id, case_status FROM case_state;`
Expected: Prem Kumar row with `case_status = 'PRE_DUE'`

Check your phone: SMS received (if today is within 10 days of `emi_due_date`).
For forced test: temporarily change `emi_due_date` in `loan_accounts` to `CURRENT_DATE + 10`.

- [ ] **Step 9: Export and commit**

Download workflow JSON from n8n UI → save as `n8n/workflows/01_wf_pre_due_sms.json`

```
Git Bash: git add n8n/workflows/01_wf_pre_due_sms.json
Git Bash: git commit -m "feat: add wf_pre_due_sms workflow"
```

---

## Task 3: wf_pre_due_voice — Pre-due confirmation call

**Files:**
- Create: `n8n/workflows/02_wf_pre_due_voice.json`

**Node sequence:**

```
Schedule Trigger → Postgres (get PRE_DUE loans at T-5) → HTTP Request (Exotel outbound call)
                → Postgres (log call scheduled)
```

> **SWAPPABLE:** Voice provider is Exotel + Sarvam AI. Contact your Exotel account team for the exact outbound call API endpoint and agent configuration. Structure below uses Exotel's standard API.

- [ ] **Step 1: Create workflow `wf_pre_due_voice` in n8n UI**

- [ ] **Step 2: Schedule Trigger**
- Cron: `0 9 * * *` (9 AM daily)
- Name: `Daily T-5 Check`

- [ ] **Step 3: Postgres — get loans 5 days from due**
- Operation: `Execute Query`
- Query:
```sql
SELECT c.id as case_id, c.loan_id, c.customer_name, c.customer_phone, c.emi_amount, c.emi_due_date
FROM case_state c
JOIN loan_accounts l ON l.loan_id = c.loan_id
WHERE l.emi_due_date - CURRENT_DATE = 5
  AND c.case_status = 'PRE_DUE';
```
- Name: `Get T-5 Loans`

- [ ] **Step 4: HTTP Request — Amazon Connect outbound call**

> # SWAPPABLE: voice provider (currently Amazon Connect)

- Method: `POST`
- URL: `https://connect.ap-south-1.amazonaws.com/contact/outbound-voice`
- Authentication: `Predefined Credential Type` → `Collections AWS`
- Body (JSON):
```json
{
  "InstanceId": "={{ $env.CONNECT_INSTANCE_ID }}",
  "ContactFlowId": "={{ $env.CONNECT_CONTACT_FLOW_ID }}",
  "SourcePhoneNumber": "={{ $env.CONNECT_SOURCE_PHONE }}",
  "DestinationPhoneNumber": "={{ $json.customer_phone }}",
  "Attributes": {
    "loan_id": "={{ $json.loan_id }}",
    "case_id": "={{ $json.case_id }}",
    "call_type": "pre_due",
    "customer_name": "={{ $json.customer_name }}",
    "emi_amount": "={{ $json.emi_amount }}"
  }
}
```
- Name: `Place Pre-Due Call (Connect)`

> Note: `$env.VARIABLE` reads from n8n's environment variables. Add CONNECT_* vars to docker-compose n8n environment section OR set them directly in n8n UI at Settings → Environment Variables.

- [ ] **Step 6: Postgres — log call initiated**
- Query:
```sql
UPDATE case_state SET voice_call_summary = 'Pre-due confirmation call initiated', updated_at = now()
WHERE id = '{{ $json.case_id }}';
```
- Name: `Log Call Initiated`

- [ ] **Step 7: Test**

Manually trigger. Check DBeaver: `voice_call_summary` updated for Prem Kumar's case.
Actual call test: update Exotel credentials and trigger → phone should ring.

- [ ] **Step 8: Export and commit**

```
Git Bash: git add n8n/workflows/02_wf_pre_due_voice.json
Git Bash: git commit -m "feat: add wf_pre_due_voice workflow"
```

---

## Task 4: wf_bounce_detection — NACH bounce + parallel fan-out

**Files:**
- Create: `n8n/workflows/03_wf_bounce_detection.json`

This is the most important trigger in the system. When NACH fails, this fires and fans out to Risk update + Engagement SMS in parallel.

**Node sequence:**

```
Webhook (NACH return) → Code (parse return) → Postgres (update case BOUNCED)
                                             ↓ [parallel branch A]
                                             → Postgres (risk_priority = HIGH)
                                             ↓ [parallel branch B]
                                             → Razorpay (create payment link)
                                             → Twilio SMS (bounce alert + link)
```

- [ ] **Step 1: Create workflow `wf_bounce_detection`**

- [ ] **Step 2: Webhook trigger node**
- Path: `/nach-bounce`
- Method: `POST`
- Authentication: None (add IP allowlist in production)
- Response mode: `Immediately`
- Name: `NACH Bounce Webhook`

The bank/NACH processor will POST to: `https://your-ngrok-url/webhook/nach-bounce`

Expected payload:
```json
{
  "loan_id": "LOAN-PK-2024-001",
  "return_code": "RTRN-005",
  "return_reason": "Technical failure",
  "bounce_date": "2024-01-15T06:00:00Z",
  "amount": 12400
}
```

- [ ] **Step 3: Code node — parse and validate**
- Code:
```javascript
const data = $input.first().json;

if (!data.loan_id || !data.return_code) {
  throw new Error('Missing loan_id or return_code in webhook payload');
}

return [{
  json: {
    loan_id: data.loan_id,
    nach_return_code: data.return_code,
    bounce_date: data.bounce_date || new Date().toISOString(),
    emi_amount: data.amount || 12400
  }
}];
```
- Name: `Parse NACH Return`

- [ ] **Step 4: Postgres — write BOUNCED status**
- Query:
```sql
UPDATE case_state SET
  case_status = 'BOUNCED',
  current_phase = 2,
  nach_return_code = '{{ $json.nach_return_code }}',
  bounce_date = '{{ $json.bounce_date }}'::timestamptz,
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}'
  AND case_status = 'PRE_DUE'
RETURNING id, loan_id, customer_name, customer_phone, emi_amount;
```
- Name: `Mark Case BOUNCED`

- [ ] **Step 5: Postgres — update risk priority (Branch A)**

Connect `Mark Case BOUNCED` to this node:
- Query:
```sql
UPDATE case_state SET
  risk_priority = 'HIGH',
  delinquency_flag = true,
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Elevate Risk Priority`

- [ ] **Step 6: HTTP Request — Razorpay payment link (Branch B)**

Also connect `Mark Case BOUNCED` to this node (creating the parallel branch):
- Method: `POST`
- URL: `https://api.razorpay.com/v1/payment_links`
- Authentication: `Basic Auth` → `Collections Razorpay`
- Body (JSON):
```json
{
  "amount": {{ $json.emi_amount * 100 }},
  "currency": "INR",
  "description": "EMI payment — {{ $json.loan_id }}",
  "customer": {
    "contact": "{{ $json.customer_phone }}"
  },
  "expire_by": {{ Math.floor(Date.now() / 1000) + 86400 }},
  "reminder_enable": false,
  "notes": {
    "loan_id": "{{ $json.loan_id }}"
  }
}
```
- Name: `Create Payment Link`

- [ ] **Step 7: Twilio node — bounce alert SMS**

Connect after `Create Payment Link`:
- Operation: `Send SMS`
- From: your Twilio number
- To: `={{ $json.customer_phone }}`
- Message: `Your EMI of ₹{{ $json.emi_amount }} could not be processed today. Please pay immediately to avoid late fees: {{ $('Create Payment Link').item.json.short_url }} — Collections Team`
- Credential: `Collections Twilio`
- Name: `Send Bounce Alert SMS`

- [ ] **Step 8: Postgres — save payment link**

Connect after `Send Bounce Alert SMS`:
- Query:
```sql
UPDATE case_state SET
  payment_link_url = '{{ $json.short_url }}',
  payment_link_expiry = now() + interval '24 hours',
  updated_at = now()
WHERE loan_id = '{{ $('Parse NACH Return').item.json.loan_id }}';
```
- Name: `Save Payment Link`

- [ ] **Step 9: Test**

In WSL (with ngrok running):
```
WSL: curl -X POST https://your-ngrok-url/webhook/nach-bounce \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","return_code":"RTRN-005","return_reason":"Technical failure","bounce_date":"2024-01-15T06:00:00Z","amount":12400}'
```

Check DBeaver:
```sql
SELECT loan_id, case_status, nach_return_code, risk_priority, delinquency_flag, payment_link_url
FROM case_state WHERE loan_id = 'LOAN-PK-2024-001';
```
Expected: `case_status=BOUNCED`, `risk_priority=HIGH`, `delinquency_flag=true`, `payment_link_url` populated.

Check phone: bounce alert SMS received with payment link.

- [ ] **Step 10: Export and commit**

```
Git Bash: git add n8n/workflows/03_wf_bounce_detection.json
Git Bash: git commit -m "feat: add wf_bounce_detection with parallel fan-out"
```

---

## Task 5: wf_voice_bot_bounce — Post-bounce discovery call

**Files:**
- Create: `n8n/workflows/04_wf_voice_bot_bounce.json`

Calls customer next morning. Voice bot captures reason code. If seizure detected, sends alternate payment link.

**Node sequence:**

```
Schedule Trigger → Postgres (get BOUNCED cases) → HTTP Request (Exotel call)
Webhook (call outcome) → Code (extract reason code) → Postgres (write reason_code)
                       → IF (account seized?) → YES: Razorpay link → Twilio SMS
```

> This workflow has TWO triggers: a schedule (T+1 AM to initiate call) and a webhook (Exotel callback with call outcome). Build them as separate workflows if easier, or use the webhook as the main trigger and schedule as a cron call to the webhook.

- [ ] **Step 1: Create workflow `wf_voice_bot_bounce`**

- [ ] **Step 2: Schedule Trigger**
- Cron: `0 9 * * *` (9 AM — calls day after bounce)
- Name: `T+1 Morning Check`

- [ ] **Step 3: Postgres — get BOUNCED cases**
- Query:
```sql
SELECT c.id as case_id, c.loan_id, c.customer_name, c.customer_phone,
       c.emi_amount, c.nach_return_code
FROM case_state c
WHERE c.case_status = 'BOUNCED'
  AND c.bounce_date::date = CURRENT_DATE - 1;
```
- Name: `Get Bounced Cases`

- [ ] **Step 4: HTTP Request — Amazon Connect bounce discovery call**

> # SWAPPABLE: voice provider (currently Amazon Connect)

- Method: `POST`
- URL: `https://connect.ap-south-1.amazonaws.com/contact/outbound-voice`
- Authentication: `Predefined Credential Type` → `Collections AWS`
- Body (JSON):
```json
{
  "InstanceId": "={{ $env.CONNECT_INSTANCE_ID }}",
  "ContactFlowId": "={{ $env.CONNECT_CONTACT_FLOW_ID }}",
  "SourcePhoneNumber": "={{ $env.CONNECT_SOURCE_PHONE }}",
  "DestinationPhoneNumber": "={{ $json.customer_phone }}",
  "Attributes": {
    "loan_id": "={{ $json.loan_id }}",
    "case_id": "={{ $json.case_id }}",
    "call_type": "bounce_discovery",
    "nach_return_code": "={{ $json.nach_return_code }}"
  }
}
```
- Name: `Place Bounce Discovery Call (Connect)`

When the call ends, the Lambda (configured in Task 0) POSTs to `/webhook/voice-outcome` with the S3 recording path.

- [ ] **Step 5: Webhook — call outcome receiver**

Add a second trigger: `Webhook`
- Path: `/voice-outcome`
- Method: `POST`
- Name: `Voice Outcome Webhook`

Exotel posts here when call ends with transcript and outcome.

- [ ] **Step 6: HTTP Request — Sarvam AI Saaras v3 STT (transcribe call recording)**

> # SWAPPABLE: voice bot vendor (currently Sarvam AI Saaras v3)

Exotel sends a `RecordingUrl` in the callback. Transcribe it with Sarvam AI:

- Method: `POST`
- URL: `https://api.sarvam.ai/speech-to-text`
- Authentication: `Predefined Credential Type` → `Voice Bot API (Sarvam AI)`
- Body (multipart/form-data):
  - `file`: download audio from `={{ $json.RecordingUrl }}` and attach as binary
  - `model`: `saaras:v3`
  - `mode`: `transcribe`
  - `language_code`: `hi-IN`
- Name: `Transcribe with Saaras v3`

> Note: n8n's HTTP Request node handles multipart. Set "Body Content Type" to `Form-Data (Multipart)`. Download the audio URL first with a separate HTTP GET node if needed, then pipe the binary to this node.

Response will contain `{ "transcript": "My bank account has been seized..." }`.

- [ ] **Step 6b: Code — extract reason code**
```javascript
const data = $input.first().json;
// Saaras v3 returns transcript in the transcript field
const transcript = (data.transcript || '').toLowerCase();

let reasonCode = 'UNKNOWN';
if (transcript.includes('seized') || transcript.includes('hold') || transcript.includes('frozen')) {
  reasonCode = 'CUSTOMER_STATED_ACCT_SEIZED';
} else if (transcript.includes('insufficient') || transcript.includes('balance')) {
  reasonCode = 'INSUFFICIENT_FUNDS';
} else if (transcript.includes('lost') || transcript.includes('wrong account')) {
  reasonCode = 'WRONG_ACCOUNT';
}

const customField = JSON.parse(data.CustomField || '{}');

return [{
  json: {
    loan_id: customField.loan_id || data.loan_id,
    case_id: customField.case_id,
    reason_code: reasonCode,
    voice_call_summary: transcript.substring(0, 500)
  }
}];
```
- Name: `Extract Reason Code`

- [ ] **Step 7: Postgres — write reason code**
- Query:
```sql
UPDATE case_state SET
  reason_code = '{{ $json.reason_code }}',
  voice_call_summary = '{{ $json.voice_call_summary }}',
  case_status = 'REASON_DISCOVERED',
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Write Reason Code`

- [ ] **Step 8: IF node — was account seized?**
- Condition: `{{ $json.reason_code }}` equals `CUSTOMER_STATED_ACCT_SEIZED`
- Name: `Account Seized?`

- [ ] **Step 9: Razorpay — alternate payment link (TRUE branch)**
- Same as Task 4 Step 6 — create a new Razorpay payment link
- Name: `Create Alternate Payment Link`

- [ ] **Step 10: Twilio SMS — send payment link**
- Message: `Hi {{ $('Get Bounced Cases').item.json.customer_name }}, I'm sorry to hear about your account issue. Please use this link to pay your EMI of ₹{{ $('Get Bounced Cases').item.json.emi_amount }} from another method: {{ $json.short_url }} (valid 24hrs) — Collections Team`
- Name: `Send Alternate Payment Link SMS`

- [ ] **Step 11: Test**

Simulate Exotel callback:
```
WSL: curl -X POST https://your-ngrok-url/webhook/voice-outcome \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","transcript":"My bank account has been seized I cannot make transactions","CustomField":"{\"case_id\":\"test\",\"loan_id\":\"LOAN-PK-2024-001\"}"}'
```

Check DBeaver:
```sql
SELECT loan_id, case_status, reason_code, voice_call_summary FROM case_state
WHERE loan_id = 'LOAN-PK-2024-001';
```
Expected: `case_status=REASON_DISCOVERED`, `reason_code=CUSTOMER_STATED_ACCT_SEIZED`

- [ ] **Step 12: Export and commit**

```
Git Bash: git add n8n/workflows/04_wf_voice_bot_bounce.json
Git Bash: git commit -m "feat: add wf_voice_bot_bounce with reason discovery"
```

---

## Task 6: wf_ocr_screenshot — AWS Textract OCR pipeline

**Files:**
- Create: `n8n/workflows/05_wf_ocr_screenshot.json`

Customer sends WhatsApp screenshot → n8n receives via Twilio webhook → uploads to S3 → Textract OCR → extract evidence → update case.

**Node sequence:**

```
Webhook (WhatsApp inbound) → Code (get image URL) → HTTP Request (download image)
→ HTTP Request (S3 upload) → HTTP Request (Textract) → Code (parse OCR)
→ IF (confidence ≥ 0.85?) → YES: Postgres (write OCR evidence, status=OCR_CONFIRMED)
                           → NO: Twilio SMS (ask to resend clearer image)
```

- [ ] **Step 1: Create workflow `wf_ocr_screenshot`**

- [ ] **Step 2: Webhook trigger — Twilio WhatsApp inbound**
- Path: `/whatsapp-inbound`
- Method: `POST`
- Name: `WhatsApp Inbound Webhook`

Configure Twilio WhatsApp Sandbox: set incoming webhook URL to `https://your-ngrok-url/webhook/whatsapp-inbound`

- [ ] **Step 3: Code — extract image URL and loan_id**
```javascript
const body = $input.first().json;

// Twilio sends MediaUrl0 for the first attached image
const imageUrl = body.MediaUrl0;
const from = body.From; // WhatsApp number: whatsapp:+919876543210
const phone = from.replace('whatsapp:', '');

if (!imageUrl) {
  return [{ json: { skip: true, message: 'No image attached' } }];
}

return [{
  json: {
    image_url: imageUrl,
    customer_phone: phone,
    media_content_type: body.MediaContentType0 || 'image/jpeg'
  }
}];
```
- Name: `Extract Image URL`

- [ ] **Step 4: Postgres — find case by phone**
- Query:
```sql
SELECT id as case_id, loan_id, customer_name FROM case_state
WHERE customer_phone = '{{ $json.customer_phone }}'
  AND case_status = 'REASON_DISCOVERED'
ORDER BY created_at DESC LIMIT 1;
```
- Name: `Find Case by Phone`

- [ ] **Step 5: HTTP Request — download image from Twilio**
- Method: `GET`
- URL: `={{ $('Extract Image URL').item.json.image_url }}`
- Authentication: `Basic Auth` → `Collections Twilio`
- Response format: `File`
- Name: `Download Screenshot`

- [ ] **Step 6: HTTP Request — upload to S3**
- Method: `PUT`
- URL: `https://s3.ap-south-1.amazonaws.com/your-bucket-name/screenshots/{{ $('Find Case by Phone').item.json.loan_id }}-{{ Date.now() }}.jpg`
- Authentication: `Predefined Credential Type` → `Collections AWS`
- Body: binary data from previous node (`{{ $binary.data }}`)
- Headers: `Content-Type: image/jpeg`
- Name: `Upload to S3`

Note: Replace `your-bucket-name` with your actual S3 bucket name. Create the bucket in AWS console if it doesn't exist.

- [ ] **Step 7: HTTP Request — AWS Textract**
- Method: `POST`
- URL: `https://textract.ap-south-1.amazonaws.com/`
- Authentication: `Predefined Credential Type` → `Collections AWS`
- Headers:
  - `Content-Type`: `application/x-amz-json-1.1`
  - `X-Amz-Target`: `Textract_20180601.DetectDocumentText`
- Body (JSON):
```json
{
  "Document": {
    "S3Object": {
      "Bucket": "your-bucket-name",
      "Name": "screenshots/{{ $('Find Case by Phone').item.json.loan_id }}-{{ Date.now() }}.jpg"
    }
  }
}
```
- Name: `Run Textract OCR`

- [ ] **Step 8: Code — parse Textract output**
```javascript
const textractData = $input.first().json;
const blocks = textractData.Blocks || [];

const lines = blocks
  .filter(b => b.BlockType === 'LINE')
  .map(b => b.Text || '')
  .join(' ');

const avgConfidence = blocks
  .filter(b => b.BlockType === 'LINE' && b.Confidence)
  .reduce((sum, b, _, arr) => sum + b.Confidence / arr.length, 0);

// Detect bank
let bank = 'UNKNOWN';
const text = lines.toUpperCase();
if (text.includes('HDFC')) bank = 'HDFC';
else if (text.includes('ICICI')) bank = 'ICICI';
else if (text.includes('SBI')) bank = 'SBI';
else if (text.includes('AXIS')) bank = 'AXIS';

// Classify error
let classification = 'Unknown error';
if (text.includes('LEGAL HOLD') || text.includes('SEIZED') || text.includes('FROZEN')) {
  classification = 'Account blocked — legal hold';
} else if (text.includes('INSUFFICIENT')) {
  classification = 'Insufficient funds';
} else if (text.includes('INVALID')) {
  classification = 'Invalid account';
}

return [{
  json: {
    ocr_extracted_text: lines.substring(0, 1000),
    ocr_bank_detected: bank,
    ocr_classification: classification,
    ocr_confidence: Math.round(avgConfidence) / 100,
    loan_id: $('Find Case by Phone').item.json.loan_id,
    case_id: $('Find Case by Phone').item.json.case_id
  }
}];
```
- Name: `Parse OCR Result`

- [ ] **Step 9: IF node — confidence check**
- Condition: `{{ $json.ocr_confidence }}` greater than or equal to `0.85`
- Name: `Confidence ≥ 0.85?`

- [ ] **Step 10: Postgres — write OCR evidence (TRUE branch)**
- Query:
```sql
UPDATE case_state SET
  ocr_extracted_text = '{{ $json.ocr_extracted_text }}',
  ocr_bank_detected = '{{ $json.ocr_bank_detected }}',
  ocr_classification = '{{ $json.ocr_classification }}',
  ocr_confidence = {{ $json.ocr_confidence }},
  case_status = 'OCR_CONFIRMED',
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Write OCR Evidence`

- [ ] **Step 11: Twilio SMS — low confidence fallback (FALSE branch)**
- Message: `Hi, we had trouble reading your screenshot clearly. Could you send a clearer image of the error message? — Collections Team`
- To: `={{ $('Extract Image URL').item.json.customer_phone }}`
- Name: `Ask for Clearer Image`

- [ ] **Step 12: Test**

Simulate WhatsApp inbound (with a real image URL for full test, or mock without image):
```
WSL: curl -X POST https://your-ngrok-url/webhook/whatsapp-inbound \
  -d "From=whatsapp:+919876543210&MediaUrl0=https://example.com/test.jpg&MediaContentType0=image/jpeg"
```

Check DBeaver:
```sql
SELECT loan_id, case_status, ocr_extracted_text, ocr_confidence, ocr_bank_detected
FROM case_state WHERE loan_id = 'LOAN-PK-2024-001';
```
Expected: `case_status=OCR_CONFIRMED`, OCR fields populated.

- [ ] **Step 13: Export and commit**

```
Git Bash: git add n8n/workflows/05_wf_ocr_screenshot.json
Git Bash: git commit -m "feat: add wf_ocr_screenshot with Textract pipeline"
```

---

## Task 7: wf_field_recommend — Field dispatch recommendation + Wait node

**Files:**
- Create: `n8n/workflows/06_wf_field_recommend.json`

After OCR confirms the account block, build a recommendation card for the supervisor and PAUSE — no dispatch until human approval.

**Node sequence:**

```
Execute Workflow Trigger (called by Orchestrator) → Postgres (get case + find nearest agent)
→ Code (build recommendation card) → Postgres (save resume token)
→ Wait node (pauses — supervisor must approve via form URL)
[Supervisor opens URL and approves]
→ Postgres (update status = FIELD_DISPATCHED) → Execute Workflow (call wf_field_collection)
```

- [ ] **Step 1: Create workflow `wf_field_recommend`**

- [ ] **Step 2: Execute Workflow Trigger**
- Node type: `Execute Workflow Trigger`
- Name: `Called by Orchestrator`

- [ ] **Step 3: Postgres — get case details + nearest agent**
- Query:
```sql
SELECT c.id as case_id, c.loan_id, c.customer_name, c.customer_phone,
       c.emi_amount, c.reason_code, c.ocr_classification, c.ocr_confidence,
       c.voice_call_summary,
       fa.agent_id, fa.name as agent_name,
       2.3 as distance_km,
       (CURRENT_TIMESTAMP + interval '24 hours')::timestamptz as slot_time
FROM case_state c
CROSS JOIN field_agents fa
WHERE c.loan_id = '{{ $json.loan_id }}'
  AND fa.available = true
LIMIT 1;
```

> The distance 2.3km is hardcoded (demo stub). In production, replace with Google Maps Distance Matrix API call.

- Name: `Get Case + Nearest Agent`

- [ ] **Step 4: Code — build recommendation card + generate token**
```javascript
const data = $input.first().json;
const token = Math.random().toString(36).substring(2) + Date.now().toString(36);

const card = {
  case_id: data.case_id,
  loan_id: data.loan_id,
  customer_name: data.customer_name,
  emi_amount: data.emi_amount,
  reason: data.reason_code,
  ocr_evidence: data.ocr_classification,
  ocr_confidence: `${Math.round(data.ocr_confidence * 100)}%`,
  voice_summary: data.voice_call_summary,
  recommended_agent: data.agent_name,
  distance_km: data.distance_km,
  slot_time: new Date(data.slot_time).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }),
  collection_method: 'Cash',
  collection_amount: data.emi_amount,
  resume_token: token
};

return [{ json: { ...data, resume_token: token, card: JSON.stringify(card) } }];
```
- Name: `Build Recommendation Card`

- [ ] **Step 5: Postgres — save resume token**
- Query:
```sql
UPDATE case_state SET
  field_agent_name = '{{ $json.agent_name }}',
  field_agent_distance_km = {{ $json.distance_km }},
  field_slot_time = '{{ $json.slot_time }}'::timestamptz,
  supervisor_resume_token = '{{ $json.resume_token }}',
  field_status = 'PENDING',
  case_status = 'FIELD_PENDING',
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Save Resume Token`

- [ ] **Step 6: Wait node — pause for supervisor**
- Resume: `On webhook call`
- Webhook suffix: `supervisor-{{ $json.resume_token }}`
- Name: `⏳ Await Supervisor Approval`

The workflow PAUSES here. n8n generates a resume URL like:
`https://your-ngrok-url/webhook-waiting/supervisor-{token}`

- [ ] **Step 7: Twilio SMS — send approval link to supervisor**

Connect BEFORE the Wait node (between "Save Resume Token" and "Await Supervisor"):
- To: supervisor's phone number (hardcode for demo: your own number)
- Message: `[APPROVAL REQUIRED] Case {{ $json.loan_id }} — {{ $json.customer_name }}. Account seized, OCR confirmed. Field agent {{ $json.agent_name }} ({{ $json.distance_km }}km). Collection: ₹{{ $json.emi_amount }} cash. Approve: {{ $execution.resumeUrl }}`
- Name: `Notify Supervisor`

- [ ] **Step 8: Postgres — update status after approval (after Wait node)**
- Query:
```sql
UPDATE case_state SET
  supervisor_approved_by = 'Vikram',
  supervisor_approved_at = now(),
  field_status = 'DISPATCHED',
  case_status = 'FIELD_DISPATCHED',
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Mark Field Dispatched`

- [ ] **Step 9: Execute Workflow — call wf_field_collection**
- Workflow: `wf_field_collection` (select by name)
- Wait for sub-workflow: `false`
- Input data: `={{ { loan_id: $json.loan_id } }}`
- Name: `Trigger Field Collection`

- [ ] **Step 10: Test**

Trigger manually (simulating Orchestrator call) with input `{ "loan_id": "LOAN-PK-2024-001" }`.

Workflow should pause at Wait node. Check n8n execution list — status shows `Waiting`.

Get the resume URL from n8n execution → open in browser → approve.

Check DBeaver:
```sql
SELECT loan_id, case_status, field_status, supervisor_approved_at
FROM case_state WHERE loan_id = 'LOAN-PK-2024-001';
```
Expected: `case_status=FIELD_DISPATCHED`, `supervisor_approved_at` populated.

- [ ] **Step 11: Export and commit**

```
Git Bash: git add n8n/workflows/06_wf_field_recommend.json
Git Bash: git commit -m "feat: add wf_field_recommend with Wait node human-in-loop"
```

---

## Task 8: wf_field_collection — Dispatch + cash collected + receipt

**Files:**
- Create: `n8n/workflows/07_wf_field_collection.json`

After supervisor approves, push case brief to field agent, wait for "collected" callback, send WhatsApp receipt.

**Node sequence:**

```
Execute Workflow Trigger → Postgres (get case) → Code (build dispatch brief)
→ HTTP Request (push to field agent app — STUB)
→ Webhook Wait (wait for "collected" callback)
→ Code (generate receipt number) → Postgres (update COLLECTED)
→ Twilio WhatsApp (send receipt to customer)
→ Execute Workflow (trigger wf_case_analysis)
```

- [ ] **Step 1: Create workflow `wf_field_collection`**

- [ ] **Step 2: Execute Workflow Trigger**
- Name: `Called by wf_field_recommend`

- [ ] **Step 3: Postgres — get full case**
- Query:
```sql
SELECT * FROM case_state WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Get Case Details`

- [ ] **Step 4: Code — build field agent dispatch brief**
```javascript
const c = $input.first().json;
return [{
  json: {
    ...c,
    dispatch_brief: {
      case_id: c.id,
      loan_id: c.loan_id,
      customer_name: c.customer_name,
      customer_phone: c.customer_phone,
      collection_amount: c.emi_amount,
      collection_method: 'Cash',
      reason: c.reason_code,
      ocr_evidence: c.ocr_classification,
      slot_time: c.field_slot_time,
      agent_name: c.field_agent_name,
      notes: 'Customer account under legal hold. Cash only. Issue receipt.'
    }
  }
}];
```
- Name: `Build Dispatch Brief`

- [ ] **Step 5: HTTP Request — push to field agent app (STUB)**

> # STUB: replace with field agent mobile app backend API

- Method: `POST`
- URL: `http://localhost:3001/api/dispatch` (placeholder — replace with real field app API)
- Body: `={{ JSON.stringify($json.dispatch_brief) }}`
- Continue on fail: `true` (so demo works even without a real field app)
- Name: `Push to Field Agent App (STUB)`

- [ ] **Step 6: Wait node — wait for "collected" callback**
- Resume: `On webhook call`
- Webhook suffix: `field-collected-{{ $json.loan_id }}`
- Name: `⏳ Wait for Collection`

Field agent app POSTs to: `https://your-ngrok-url/webhook-waiting/field-collected-{loan_id}` when cash is collected.

- [ ] **Step 7: Code — generate receipt number**
```javascript
const receiptNumber = 'FLD-' + Math.floor(10000 + Math.random() * 90000);
return [{
  json: {
    ...($input.first().json),
    receipt_number: receiptNumber
  }
}];
```
- Name: `Generate Receipt`

- [ ] **Step 8: Postgres — update COLLECTED**
- Query:
```sql
UPDATE case_state SET
  field_status = 'COLLECTED',
  case_status = 'COLLECTED',
  field_collected_at = now(),
  field_receipt_number = '{{ $json.receipt_number }}',
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Mark COLLECTED`

- [ ] **Step 9: Twilio WhatsApp — send receipt**
- To: `whatsapp:{{ $('Get Case Details').item.json.customer_whatsapp }}`
- Message: `Payment of ₹{{ $('Get Case Details').item.json.emi_amount }} received by our representative {{ $('Get Case Details').item.json.field_agent_name }}. Receipt no: #{{ $json.receipt_number }}. Thank you. — Collections Team`
- Name: `Send WhatsApp Receipt`

- [ ] **Step 10: Execute Workflow — trigger case analysis**
- Workflow: `wf_case_analysis`
- Wait: `false`
- Input: `={{ { loan_id: $('Get Case Details').item.json.loan_id } }}`
- Name: `Trigger Case Analysis`

- [ ] **Step 11: Test**

Trigger manually with `{ "loan_id": "LOAN-PK-2024-001" }`.

Simulate field agent "collected" callback:
```
WSL: curl -X POST "https://your-ngrok-url/webhook-waiting/field-collected-LOAN-PK-2024-001" \
  -H "Content-Type: application/json" -d '{"collected": true}'
```

Check DBeaver:
```sql
SELECT loan_id, case_status, field_status, field_receipt_number, field_collected_at
FROM case_state WHERE loan_id = 'LOAN-PK-2024-001';
```
Expected: `case_status=COLLECTED`, `field_receipt_number` populated.

Check WhatsApp: receipt message received.

- [ ] **Step 12: Export and commit**

```
Git Bash: git add n8n/workflows/07_wf_field_collection.json
Git Bash: git commit -m "feat: add wf_field_collection with receipt and handoff"
```

---

## Task 9: wf_case_analysis — AWS Bedrock AI case analysis

**Files:**
- Create: `n8n/workflows/08_wf_case_analysis.json`

Reads full case thread, calls AWS Bedrock Claude to decide resolution path, allocates to tele team.

**Node sequence:**

```
Execute Workflow Trigger → Postgres (get full case) → Code (build Bedrock prompt)
→ HTTP Request (AWS Bedrock) → Code (parse AI response)
→ Postgres (write resolution_path + tele brief + status=REHAB_ALLOCATED)
→ Execute Workflow (trigger wf_tele_rehab)
```

- [ ] **Step 1: Create workflow `wf_case_analysis`**

- [ ] **Step 2: Execute Workflow Trigger**
- Name: `Called after COLLECTED`

- [ ] **Step 3: Postgres — get full case thread**
- Query:
```sql
SELECT * FROM case_state WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Get Full Case Thread`

- [ ] **Step 4: Code — build Bedrock prompt**
```javascript
const c = $input.first().json;

const systemPrompt = `You are an AI collections case analyst for an Indian lending company. 
Analyze the collections case and determine the best resolution path. 
Respond ONLY with valid JSON, no other text.`;

const userPrompt = `Analyze this case:

LOAN: ${c.loan_id} | Customer: ${c.customer_name}
NACH Return: ${c.nach_return_code}
Customer Reason: ${c.reason_code}
OCR Evidence: ${c.ocr_extracted_text}
Bank: ${c.ocr_bank_detected} | Classification: ${c.ocr_classification} | Confidence: ${c.ocr_confidence}
Voice Summary: ${c.voice_call_summary}
Payment Recovered: ${c.field_status === 'COLLECTED' ? 'Yes via field agent' : 'No'}

Respond with JSON:
{
  "resolution_path": "NACH_REREGISTER" or "LEGAL_ACTION" or "PAYMENT_PLAN" or "MANUAL_REVIEW",
  "case_summary": "max 200 word summary",
  "tele_brief": "max 100 word brief for tele-caller",
  "priority": "HIGH" or "MEDIUM" or "LOW"
}`;

return [{
  json: {
    loan_id: c.loan_id,
    system_prompt: systemPrompt,
    user_prompt: userPrompt
  }
}];
```
- Name: `Build Bedrock Prompt`

- [ ] **Step 5: HTTP Request — AWS Bedrock**
- Method: `POST`
- URL: `https://bedrock-runtime.ap-south-1.amazonaws.com/model/anthropic.claude-3-5-sonnet-20241022-v2:0/invoke`
- Authentication: `Predefined Credential Type` → `Collections AWS`
- Headers:
  - `Content-Type`: `application/json`
- Body (JSON):
```json
{
  "anthropic_version": "bedrock-2023-05-31",
  "max_tokens": 1024,
  "system": "={{ $json.system_prompt }}",
  "messages": [
    {
      "role": "user",
      "content": "={{ $json.user_prompt }}"
    }
  ]
}
```
- Name: `Call AWS Bedrock Claude`

Note: Enable Claude 3.5 Sonnet in your AWS Bedrock console (ap-south-1) under Model Access before this will work.

- [ ] **Step 6: Code — parse Bedrock response**
```javascript
const response = $input.first().json;
const content = response.content?.[0]?.text || '{}';

let parsed;
try {
  parsed = JSON.parse(content);
} catch (e) {
  parsed = {
    resolution_path: 'MANUAL_REVIEW',
    case_summary: 'AI analysis failed — manual review required.',
    tele_brief: 'Please review this case manually.',
    priority: 'HIGH'
  };
}

return [{
  json: {
    loan_id: $('Get Full Case Thread').item.json.loan_id,
    ai_resolution_path: parsed.resolution_path,
    ai_case_summary: parsed.case_summary,
    tele_brief: parsed.tele_brief,
    priority: parsed.priority
  }
}];
```
- Name: `Parse AI Response`

- [ ] **Step 7: Postgres — write resolution + allocate**
- Query:
```sql
UPDATE case_state SET
  ai_resolution_path = '{{ $json.ai_resolution_path }}',
  ai_case_summary = '{{ $json.ai_case_summary }}',
  case_status = 'REHAB_ALLOCATED',
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Write Resolution Path`

- [ ] **Step 8: Execute Workflow — trigger tele rehab**
- Workflow: `wf_tele_rehab`
- Wait: `false`
- Input: `={{ { loan_id: $json.loan_id, tele_brief: $json.tele_brief } }}`
- Name: `Trigger Tele Rehab`

- [ ] **Step 9: Test**

Trigger manually with `{ "loan_id": "LOAN-PK-2024-001" }`.

Check DBeaver:
```sql
SELECT loan_id, case_status, ai_resolution_path, ai_case_summary
FROM case_state WHERE loan_id = 'LOAN-PK-2024-001';
```
Expected: `case_status=REHAB_ALLOCATED`, `ai_resolution_path=NACH_REREGISTER`, `ai_case_summary` filled.

- [ ] **Step 10: Export and commit**

```
Git Bash: git add n8n/workflows/08_wf_case_analysis.json
Git Bash: git commit -m "feat: add wf_case_analysis with AWS Bedrock integration"
```

---

## Task 10: wf_tele_rehab — Tele brief + NACH re-registration

**Files:**
- Create: `n8n/workflows/09_wf_tele_rehab.json`

Sends pre-filled brief to tele team, waits for e-mandate submission confirmation.

**Node sequence:**

```
Execute Workflow Trigger → Postgres (get case) → Twilio SMS (send brief to tele team)
→ Wait node (wait for e-mandate webhook from bank)
→ Postgres (write new NACH details + status=NACH_REREGISTERED)
```

- [ ] **Step 1: Create workflow `wf_tele_rehab`**

- [ ] **Step 2: Execute Workflow Trigger**
- Name: `Called by wf_case_analysis`

- [ ] **Step 3: Postgres — get case + AI brief**
- Query:
```sql
SELECT loan_id, customer_name, customer_phone, emi_amount,
       ai_resolution_path, ai_case_summary
FROM case_state WHERE loan_id = '{{ $json.loan_id }}';
```
- Name: `Get Case and Brief`

- [ ] **Step 4: Twilio SMS — brief to tele team**

Send the brief to the tele-caller (Anjali's phone number — set in your .env or hardcode for demo):
- To: `+91TELE_CALLER_NUMBER` (replace with Anjali's number)
- Message: `[TELE TASK] Case {{ $json.loan_id }} — {{ $json.customer_name }}. Action: NACH Re-registration. Brief: {{ $json.ai_case_summary }}. Call customer at {{ $json.customer_phone }}. SLA: 48hrs.`
- Name: `Send Brief to Tele Team`

- [ ] **Step 5: Wait node — wait for e-mandate confirmation**
- Resume: `On webhook call`
- Webhook suffix: `emandate-{{ $json.loan_id }}`
- Name: `⏳ Wait for E-Mandate`

Tele team confirms by POSTing to: `https://your-ngrok-url/webhook-waiting/emandate-{loan_id}`

- [ ] **Step 6: Postgres — write new NACH details**
- Query:
```sql
UPDATE case_state SET
  tele_caller_name = '{{ $json.tele_caller_name || "Anjali" }}',
  new_nach_bank = '{{ $json.new_bank || "ICICI" }}',
  new_nach_account_last4 = '{{ $json.account_last4 || "4721" }}',
  new_nach_mandate_type = '{{ $json.mandate_type || "E-mandate (net banking)" }}',
  new_nach_status = 'SUBMITTED',
  case_status = 'NACH_REREGISTERED',
  updated_at = now()
WHERE loan_id = '{{ $('Get Case and Brief').item.json.loan_id }}';
```
- Name: `Write New NACH Details`

- [ ] **Step 7: Test**

Trigger manually. Simulate e-mandate confirmation:
```
WSL: curl -X POST "https://your-ngrok-url/webhook-waiting/emandate-LOAN-PK-2024-001" \
  -H "Content-Type: application/json" \
  -d '{"new_bank":"ICICI","account_last4":"4721","mandate_type":"E-mandate (net banking)","tele_caller_name":"Anjali"}'
```

Check DBeaver:
```sql
SELECT loan_id, case_status, new_nach_bank, new_nach_account_last4, new_nach_status
FROM case_state WHERE loan_id = 'LOAN-PK-2024-001';
```
Expected: `case_status=NACH_REREGISTERED`, `new_nach_bank=ICICI`.

- [ ] **Step 8: Export and commit**

```
Git Bash: git add n8n/workflows/09_wf_tele_rehab.json
Git Bash: git commit -m "feat: add wf_tele_rehab with e-mandate Wait node"
```

---

## Task 11: wf_next_cycle_monitor — Next cycle verification

**Files:**
- Create: `n8n/workflows/10_wf_next_cycle_monitor.json`

Three responsibilities: (1) pre-due confirmation call, (2) T-1 WhatsApp reminder, (3) NACH success → case closed.

**Node sequence (NACH success path):**

```
Webhook (NACH success) → Code (parse) → Postgres (write SUCCESS, CLOSED)
                       → Postgres (clear risk, delinquency_flag=false)
```

**Node sequence (pre-due reminder path):**

```
Schedule Trigger → Postgres (get NACH_REREGISTERED cases near due) 
→ Twilio (WhatsApp reminder with new account + Razorpay fallback link)
```

- [ ] **Step 1: Create workflow `wf_next_cycle_monitor`**

- [ ] **Step 2: Webhook trigger — NACH success**
- Path: `/nach-success`
- Method: `POST`
- Name: `NACH Success Webhook`

- [ ] **Step 3: Code — parse NACH success payload**
```javascript
const data = $input.first().json;
return [{
  json: {
    loan_id: data.loan_id,
    success: data.status === 'SUCCESS' || data.status === 'PROCESSED',
    amount: data.amount,
    account_last4: data.account_last4,
    processed_at: data.processed_at || new Date().toISOString()
  }
}];
```
- Name: `Parse NACH Success`

- [ ] **Step 4: Postgres — close case**
- Query:
```sql
UPDATE case_state SET
  next_cycle_nach_result = 'SUCCESS',
  case_status = 'CLOSED',
  case_closed_at = now(),
  risk_priority = 'NORMAL',
  delinquency_flag = false,
  updated_at = now()
WHERE loan_id = '{{ $json.loan_id }}'
  AND case_status = 'NEXT_CYCLE';
```
- Name: `Close Case`

- [ ] **Step 5: Schedule trigger — next cycle WhatsApp reminder**
- Cron: `0 9 * * *` (daily — checks who needs T-1 reminder)
- Name: `Daily Next Cycle Check`

- [ ] **Step 6: Postgres — get cases needing reminder**
- Query:
```sql
SELECT c.loan_id, c.customer_name, c.customer_whatsapp, c.emi_amount,
       c.new_nach_bank, c.new_nach_account_last4,
       l.emi_due_date as next_due_date
FROM case_state c
JOIN loan_accounts l ON l.loan_id = c.loan_id
WHERE c.case_status = 'NEXT_CYCLE'
  AND l.emi_due_date - CURRENT_DATE = 1;
```
- Name: `Get Next Cycle Cases`

- [ ] **Step 7: Razorpay — create fallback payment link**
- Same as Task 4 Step 6 — create payment link
- Name: `Create Fallback Payment Link`

- [ ] **Step 8: Twilio WhatsApp — send reminder**
- To: `whatsapp:{{ $json.customer_whatsapp }}`
- Message: `Hi {{ $json.customer_name }}, your EMI of ₹{{ $json.emi_amount }} will be auto-debited tomorrow from your {{ $json.new_nach_bank }} account (****{{ $json.new_nach_account_last4 }}). We hope everything goes smoothly this time! Need to pay manually? {{ $('Create Fallback Payment Link').item.json.short_url }} — Collections Team`
- Name: `Send Next Cycle WhatsApp`

- [ ] **Step 9: Test — NACH success**

```
WSL: curl -X POST https://your-ngrok-url/webhook/nach-success \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","status":"SUCCESS","amount":12400,"account_last4":"4721"}'
```

Check DBeaver:
```sql
SELECT loan_id, case_status, next_cycle_nach_result, case_closed_at, risk_priority, delinquency_flag
FROM case_state WHERE loan_id = 'LOAN-PK-2024-001';
```
Expected: `case_status=CLOSED`, `delinquency_flag=false`, `risk_priority=NORMAL`.

- [ ] **Step 10: Export and commit**

```
Git Bash: git add n8n/workflows/10_wf_next_cycle_monitor.json
Git Bash: git commit -m "feat: add wf_next_cycle_monitor — NACH success closes case"
```

---

## Task 12: Orchestrator — Central event router

**Files:**
- Create: `n8n/workflows/00_orchestrator.json`

The Orchestrator is built last — after all sub-workflows exist. It reads `case_status` and routes to the right sub-workflow.

**Node sequence:**

```
[Multiple triggers] → Postgres (read case_status) → Switch (route by status + event type)
→ Execute Workflow (call appropriate sub-workflow)
```

- [ ] **Step 1: Create workflow `Orchestrator — Collections`**

- [ ] **Step 2: Add all triggers**

Add these trigger nodes (they can all coexist in one workflow):

| Trigger | Path/Schedule | Purpose |
|---|---|---|
| Webhook | `/nach-bounce` | NACH bounce from bank |
| Webhook | `/whatsapp-inbound` | Customer WhatsApp screenshot |
| Webhook | `/voice-outcome` | Sarvam/Exotel call outcome |
| Webhook | `/nach-success` | NACH debit success |
| Schedule | `0 8 * * *` | Daily EMI check (pre-due SMS) |
| Schedule | `0 9 * * *` | Daily voice call check |

> Note: In n8n 2.x, one workflow can have multiple trigger nodes. All active triggers route into the same workflow.

- [ ] **Step 3: Postgres — read case status**
- Query:
```sql
SELECT c.loan_id, c.case_status, c.current_phase
FROM case_state c
WHERE c.loan_id = '{{ $json.loan_id || $json.From?.replace("whatsapp:","") }}'
ORDER BY created_at DESC LIMIT 1;
```
- Name: `Read Case Status`

- [ ] **Step 4: Switch node — route by case_status**

Add routing rules:
| Condition | Value | Routes to |
|---|---|---|
| `case_status` equals | `PRE_DUE` | → Execute Workflow: wf_pre_due_sms or wf_pre_due_voice |
| `case_status` equals | `BOUNCED` | → Execute Workflow: wf_voice_bot_bounce |
| `case_status` equals | `REASON_DISCOVERED` | → Execute Workflow: wf_ocr_screenshot |
| `case_status` equals | `OCR_CONFIRMED` | → Execute Workflow: wf_field_recommend |
| `case_status` equals | `COLLECTED` | → Execute Workflow: wf_case_analysis |
| `case_status` equals | `REHAB_ALLOCATED` | → Execute Workflow: wf_tele_rehab |
| `case_status` equals | `NACH_REREGISTERED` | → Execute Workflow: wf_next_cycle_monitor |

- Name: `Route by Status`

- [ ] **Step 5: Add Execute Workflow nodes for each route**

For each branch of the Switch node, add an `Execute Workflow` node:
- Select the corresponding sub-workflow by name
- Pass `loan_id` as input
- Wait for sub-workflow: `false` (fire and forget)

- [ ] **Step 6: Test Orchestrator routing**

Reset Prem Kumar's case to `PRE_DUE`:
```
WSL: docker compose exec postgres psql -U n8n -d n8n -c \
  "UPDATE case_state SET case_status='PRE_DUE' WHERE loan_id='LOAN-PK-2024-001';"
```

Trigger NACH bounce webhook → verify Orchestrator reads `PRE_DUE` but routes to `BOUNCED` handler via the bounce webhook path.

- [ ] **Step 7: Export and commit**

```
Git Bash: git add n8n/workflows/00_orchestrator.json
Git Bash: git commit -m "feat: add Orchestrator workflow — central event router"
```

---

## Task 13: End-to-end test — Full Prem Kumar journey

Run the full 13-step scenario from scratch.

- [ ] **Step 1: Reset database to clean state**

```
WSL: docker compose exec postgres psql -U n8n -d n8n -c \
  "DELETE FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
```

```
WSL: docker compose exec postgres psql -U n8n -d n8n -c \
  "UPDATE loan_accounts SET emi_due_date = CURRENT_DATE + 10 WHERE loan_id='LOAN-PK-2024-001';"
```

- [ ] **Step 2: Trigger Pre-Due SMS (Step 1)**

Manually run `wf_pre_due_sms`. Verify SMS received + `case_status=PRE_DUE` in DBeaver.

- [ ] **Step 3: Trigger NACH bounce (Step 4)**

```
WSL: curl -X POST https://your-ngrok-url/webhook/nach-bounce \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","return_code":"RTRN-005","return_reason":"Technical failure","amount":12400}'
```
Verify: `case_status=BOUNCED`, `risk_priority=HIGH`, bounce SMS received.

- [ ] **Step 4: Simulate voice bot outcome (Step 5)**

```
WSL: curl -X POST https://your-ngrok-url/webhook/voice-outcome \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","transcript":"My bank account has been seized","CustomField":"{\"loan_id\":\"LOAN-PK-2024-001\"}"}'
```
Verify: `case_status=REASON_DISCOVERED`, `reason_code=CUSTOMER_STATED_ACCT_SEIZED`.

- [ ] **Step 5: Simulate WhatsApp screenshot (Step 6)**

```
WSL: curl -X POST https://your-ngrok-url/webhook/whatsapp-inbound \
  -d "From=whatsapp:+919876543210&MediaUrl0=https://your-s3-test-image-url&MediaContentType0=image/jpeg"
```
Verify: `case_status=OCR_CONFIRMED`, OCR fields populated.

- [ ] **Step 6: Run field recommend + supervisor approval (Steps 7-8)**

Manually trigger `wf_field_recommend` with `{ "loan_id": "LOAN-PK-2024-001" }`.
Check SMS for supervisor approval link.
Open approval link → approve.
Verify: `case_status=FIELD_DISPATCHED`.

- [ ] **Step 7: Simulate field collection (Step 8)**

```
WSL: curl -X POST "https://your-ngrok-url/webhook-waiting/field-collected-LOAN-PK-2024-001" \
  -H "Content-Type: application/json" -d '{"collected":true}'
```
Verify: `case_status=COLLECTED`. WhatsApp receipt received.

- [ ] **Step 8: Run AI case analysis (Step 9)**

Manually trigger `wf_case_analysis` with `{ "loan_id": "LOAN-PK-2024-001" }`.
Verify: `case_status=REHAB_ALLOCATED`, `ai_resolution_path=NACH_REREGISTER`.

- [ ] **Step 9: Simulate e-mandate completion (Step 10)**

```
WSL: curl -X POST "https://your-ngrok-url/webhook-waiting/emandate-LOAN-PK-2024-001" \
  -H "Content-Type: application/json" \
  -d '{"new_bank":"ICICI","account_last4":"4721","mandate_type":"E-mandate (net banking)","tele_caller_name":"Anjali"}'
```
Verify: `case_status=NACH_REREGISTERED`.

- [ ] **Step 10: Simulate NACH success (Step 13)**

```
WSL: curl -X POST https://your-ngrok-url/webhook/nach-success \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","status":"SUCCESS","amount":12400,"account_last4":"4721"}'
```
Verify: `case_status=CLOSED`, `delinquency_flag=false`, `case_closed_at` populated.

- [ ] **Step 11: Final state check**

```sql
SELECT loan_id, case_status, risk_priority, delinquency_flag,
       reason_code, ocr_confidence, field_receipt_number,
       ai_resolution_path, new_nach_bank, case_closed_at
FROM case_state WHERE loan_id = 'LOAN-PK-2024-001';
```

Expected final state:
```
case_status        = CLOSED
risk_priority      = NORMAL
delinquency_flag   = false
reason_code        = CUSTOMER_STATED_ACCT_SEIZED
ocr_confidence     = 0.96 (approx)
field_receipt_number = FLD-XXXXX
ai_resolution_path = NACH_REREGISTER
new_nach_bank      = ICICI
case_closed_at     = [timestamp]
```

- [ ] **Step 12: Final commit**

```
Git Bash: git add n8n/workflows/
Git Bash: git commit -m "feat: complete all 11 n8n workflows — full Prem Kumar journey"
```

---

## Verification Checklist (before declaring Plan 2 complete)

- [ ] All 11 workflow JSON files exist in `n8n/workflows/`
- [ ] `import.sh` works: `bash n8n/import.sh` imports all workflows on fresh n8n
- [ ] `wf_pre_due_sms`: SMS sent, case_status = PRE_DUE
- [ ] `wf_bounce_detection`: bounce recorded, risk HIGH, SMS with payment link sent
- [ ] `wf_voice_bot_bounce`: reason_code = CUSTOMER_STATED_ACCT_SEIZED
- [ ] `wf_ocr_screenshot`: OCR fields written, confidence ≥ 0.85
- [ ] `wf_field_recommend`: Wait node pauses, supervisor approval link works
- [ ] `wf_field_collection`: WhatsApp receipt sent, case_status = COLLECTED
- [ ] `wf_case_analysis`: Bedrock returns NACH_REREGISTER
- [ ] `wf_tele_rehab`: new_nach_bank written, case_status = NACH_REREGISTERED
- [ ] `wf_next_cycle_monitor`: NACH success closes case, delinquency_flag = false
- [ ] End-to-end: full 13-step journey runs clean, final state = CLOSED
