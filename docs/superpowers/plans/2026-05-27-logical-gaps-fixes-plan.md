# Logical Gaps Fixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix all 9 logical gaps in the n8n collections orchestration system so the demo runs correctly end-to-end without misleading behaviour.

**Architecture:** Edit n8n workflow JSON files directly + re-import after each group. DB migrations run once via docker exec. Backend and frontend changes are standard FastAPI/React additions. Approach B: file order (orchestrator → bounce detection → field collection → voice bot → next cycle → backend+frontend → script).

**Tech Stack:** n8n workflow JSON (direct edit), PostgreSQL ALTER TABLE migrations, FastAPI (Python 3.12, httpx), React 18 + TypeScript + HeroUI v3, Python 3.12 CLI script.

---

## File Map

| File | Change |
|---|---|
| `postgres/init/01_case_state.sql` | Add 2 columns for fresh installs |
| `postgres/migrations/001_add_payment_link_id.sql` | CREATE |
| `postgres/migrations/002_add_voice_call_attempts.sql` | CREATE |
| `n8n/workflows/00_orchestrator.json` | Add 4 nodes (Wait, Postgres check, IF, Razorpay webhook path) |
| `n8n/workflows/03_wf_bounce_detection.json` | Add IF node, update Save Payment Link query |
| `n8n/workflows/07_wf_field_collection.json` | Replace fake HTTP node, add 2 new nodes, wire connections |
| `n8n/workflows/04_wf_voice_bot_bounce.json` | Add 5 nodes after Place Bounce Discovery Call |
| `n8n/workflows/10_wf_next_cycle_monitor.json` | Add webhook trigger node wired to Get Next Cycle Cases |
| `backend/routers/actions.py` | Add `call-customer` and `trigger-next-cycle` endpoints |
| `docker-compose.yml` | Add Twilio + WEBHOOK_URL env vars to backend service |
| `frontend/src/pages/TeleCaller.tsx` | Add "Call Customer" button |
| `frontend/src/pages/CaseDetail.tsx` | Add "Trigger NACH Check" button for NEXT_CYCLE cases |
| `scripts/update_ngrok_url.py` | CREATE |

---

## Before You Start

Ensure Docker is running:
```bash
# Git Bash
docker compose ps
```
Expected: `n8n`, `postgres`, `backend`, `frontend` all `Up`.

---

## Task 0: DB Migrations

**Files:**
- Create: `postgres/migrations/001_add_payment_link_id.sql`
- Create: `postgres/migrations/002_add_voice_call_attempts.sql`
- Modify: `postgres/init/01_case_state.sql`

- [ ] **Step 1: Create migration 001**

Create `postgres/migrations/001_add_payment_link_id.sql`:
```sql
-- Gap 3: store Razorpay plink_xxx ID for webhook matching
ALTER TABLE case_state
  ADD COLUMN IF NOT EXISTS payment_link_id VARCHAR(100);
```

- [ ] **Step 2: Create migration 002**

Create `postgres/migrations/002_add_voice_call_attempts.sql`:
```sql
-- Gap 6: track voice call retry count
ALTER TABLE case_state
  ADD COLUMN IF NOT EXISTS voice_call_attempts INT DEFAULT 0;
```

- [ ] **Step 3: Update 01_case_state.sql for fresh installs**

In `postgres/init/01_case_state.sql`, find the `-- REASON DISCOVERY` block and add two columns after `payment_link_expiry`:
```sql
  payment_link_expiry     TIMESTAMPTZ,
  payment_link_id         VARCHAR(100),
  voice_call_attempts     INT DEFAULT 0,
```

- [ ] **Step 4: Run migrations against running Postgres**

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "ALTER TABLE case_state ADD COLUMN IF NOT EXISTS payment_link_id VARCHAR(100); ALTER TABLE case_state ADD COLUMN IF NOT EXISTS voice_call_attempts INT DEFAULT 0;"
```

Expected output:
```
ALTER TABLE
ALTER TABLE
```

- [ ] **Step 5: Verify columns exist**

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "\d case_state" | grep -E "payment_link_id|voice_call_attempts"
```

Expected:
```
 payment_link_id         | character varying(100)  |
 voice_call_attempts     | integer                 |
```

- [ ] **Step 6: Commit**

```bash
# Git Bash
git add postgres/migrations/001_add_payment_link_id.sql postgres/migrations/002_add_voice_call_attempts.sql postgres/init/01_case_state.sql
git commit -m "$(cat <<'EOF'
feat: add payment_link_id and voice_call_attempts columns to case_state

Gap 3 needs payment_link_id to match Razorpay webhooks to cases.
Gap 6 needs voice_call_attempts to track retry count before escalation.

Co-Authored-By: Claude Code <noreply@anthropic.com>
EOF
)"
```

---

## Task 1: Orchestrator — Gaps 1 + 2

**Files:**
- Modify: `n8n/workflows/00_orchestrator.json`

### Gap 1: Insert Wait + payment check between BOUNCED routing and voice bot

Current connections in orchestrator:
```
Route by Status (output 0 = BOUNCED) → Call wf_voice_bot_bounce
```

New connections:
```
Route by Status (output 0 = BOUNCED) → Wait for Payment Window
Wait for Payment Window → Check Payment Status
Check Payment Status → IF Already Paid?
IF Already Paid? (true) → Call wf_case_analysis
IF Already Paid? (false) → Call wf_voice_bot_bounce
```

- [ ] **Step 1: Add 3 new nodes to the nodes array**

Open `n8n/workflows/00_orchestrator.json`. In the `"nodes"` array, add these three objects after the last existing node:

```json
{
  "id": "gap1-wait-001",
  "name": "Wait for Payment Window",
  "type": "n8n-nodes-base.wait",
  "typeVersion": 1.1,
  "position": [990, 180],
  "parameters": {
    "resume": "timeInterval",
    "amount": 30,
    "unit": "minutes"
  }
},
{
  "id": "gap1-pg-001",
  "name": "Check Payment Status",
  "type": "n8n-nodes-base.postgres",
  "typeVersion": 2.5,
  "position": [1220, 180],
  "parameters": {
    "operation": "executeQuery",
    "query": "SELECT case_status FROM case_state WHERE loan_id = '{{ $json.loan_id }}' ORDER BY created_at DESC LIMIT 1"
  },
  "credentials": {
    "postgres": {
      "id": "1",
      "name": "Collections Postgres"
    }
  }
},
{
  "id": "gap1-if-001",
  "name": "IF Already Paid?",
  "type": "n8n-nodes-base.if",
  "typeVersion": 2.2,
  "position": [1450, 180],
  "parameters": {
    "conditions": {
      "options": { "caseSensitive": false },
      "conditions": [
        {
          "leftValue": "={{ $json.case_status }}",
          "rightValue": "COLLECTED",
          "operator": { "type": "string", "operation": "equals" }
        }
      ],
      "combinator": "and"
    }
  }
}
```

- [ ] **Step 2: Move Call wf_voice_bot_bounce to the right**

Find the node with `"name": "Call wf_voice_bot_bounce"` and change its position to `[1680, 100]`.

- [ ] **Step 3: Update connections**

In the `"connections"` object, make these changes:

**Remove** the old `Route by Status` output 0 → Call wf_voice_bot_bounce connection. Find `"Route by Status"` in connections and change output 0 from pointing to `Call wf_voice_bot_bounce` to pointing to `Wait for Payment Window`:

```json
"Route by Status": {
  "main": [
    [{"node": "Wait for Payment Window", "type": "main", "index": 0}],
    [{"node": "Call wf_ocr_screenshot", "type": "main", "index": 0}],
    [{"node": "Call wf_field_recommend", "type": "main", "index": 0}],
    [{"node": "Call wf_case_analysis", "type": "main", "index": 0}],
    [{"node": "Call wf_tele_rehab", "type": "main", "index": 0}],
    [{"node": "Call wf_next_cycle_monitor", "type": "main", "index": 0}]
  ]
}
```

**Add** new connections for the 3 new nodes:

```json
"Wait for Payment Window": {
  "main": [[{"node": "Check Payment Status", "type": "main", "index": 0}]]
},
"Check Payment Status": {
  "main": [[{"node": "IF Already Paid?", "type": "main", "index": 0}]]
},
"IF Already Paid?": {
  "main": [
    [{"node": "Call wf_case_analysis", "type": "main", "index": 0}],
    [{"node": "Call wf_voice_bot_bounce", "type": "main", "index": 0}]
  ]
}
```

> **Note for testing:** Change `"amount": 30` to `"amount": 1` on the Wait node to speed up demo testing. Change back to 30 before investor demo.

### Gap 2: Add Razorpay payment webhook path

- [ ] **Step 4: Add 4 new nodes for the Razorpay path**

In the `"nodes"` array, add:

```json
{
  "id": "gap2-webhook-001",
  "name": "Razorpay Payment Trigger",
  "type": "n8n-nodes-base.webhook",
  "typeVersion": 2,
  "position": [250, 600],
  "parameters": {
    "httpMethod": "POST",
    "path": "razorpay-payment",
    "responseMode": "lastNode",
    "options": {}
  }
},
{
  "id": "gap2-set-001",
  "name": "Extract Loan ID from Razorpay",
  "type": "n8n-nodes-base.set",
  "typeVersion": 3.4,
  "position": [480, 600],
  "parameters": {
    "mode": "manual",
    "assignments": {
      "assignments": [
        {
          "id": "1",
          "name": "loan_id",
          "value": "={{ $json.body.payload.payment_link.entity.reference_id.replace(/-\\d+$/, '') }}",
          "type": "string"
        },
        {
          "id": "2",
          "name": "payment_link_id",
          "value": "={{ $json.body.payload.payment_link.entity.id }}",
          "type": "string"
        }
      ]
    },
    "options": {}
  }
},
{
  "id": "gap2-pg-001",
  "name": "Mark Case Collected via Razorpay",
  "type": "n8n-nodes-base.postgres",
  "typeVersion": 2.5,
  "position": [710, 600],
  "parameters": {
    "operation": "executeQuery",
    "query": "UPDATE case_state SET case_status = 'COLLECTED', field_status = 'COLLECTED', field_collected_at = now(), field_receipt_number = 'RPAY-' || substring(md5(random()::text), 1, 8), updated_at = now() WHERE loan_id = '{{ $json.loan_id }}' RETURNING loan_id, case_status"
  },
  "credentials": {
    "postgres": {
      "id": "1",
      "name": "Collections Postgres"
    }
  }
},
{
  "id": "gap2-wf-001",
  "name": "Call wf_case_analysis (Razorpay)",
  "type": "n8n-nodes-base.executeWorkflow",
  "typeVersion": 1.2,
  "position": [940, 600],
  "parameters": {
    "source": "database",
    "workflowId": {
      "__rl": true,
      "value": "eTsbTJ8avBu5C05v",
      "mode": "id"
    },
    "options": {
      "waitForSubWorkflow": false
    },
    "workflowInputs": {
      "mappingMode": "defineBelow",
      "value": {
        "loan_id": "={{ $('Extract Loan ID from Razorpay').item.json.loan_id }}"
      }
    }
  }
}
```

- [ ] **Step 5: Add connections for Gap 2 nodes**

Add to the `"connections"` object:

```json
"Razorpay Payment Trigger": {
  "main": [[{"node": "Extract Loan ID from Razorpay", "type": "main", "index": 0}]]
},
"Extract Loan ID from Razorpay": {
  "main": [[{"node": "Mark Case Collected via Razorpay", "type": "main", "index": 0}]]
},
"Mark Case Collected via Razorpay": {
  "main": [[{"node": "Call wf_case_analysis (Razorpay)", "type": "main", "index": 0}]]
}
```

- [ ] **Step 6: Import the orchestrator**

```bash
# Git Bash — run from repo root
N8N_API_KEY=$(grep '^N8N_API_KEY=' .env | cut -d'=' -f2-)
EXISTING=$(curl -s "http://localhost:5679/api/v1/workflows?limit=250" -H "X-N8N-API-KEY: $N8N_API_KEY")
WF_ID=$(python -c "import json,sys; data=json.loads('$EXISTING'); items=data.get('data',data) if isinstance(data,dict) else data; [print(w['id']) for w in items if w.get('name')=='Orchestrator — Collections']")
python -c "
import json
with open('n8n/workflows/00_orchestrator.json') as f:
    wf = json.load(f)
wf.pop('tags', None); wf.pop('staticData', None)
print(json.dumps(wf))
" > /tmp/orc.json
curl -s -X PUT "http://localhost:5679/api/v1/workflows/$WF_ID" \
  -H "X-N8N-API-KEY: $N8N_API_KEY" \
  -H "Content-Type: application/json" \
  -d @/tmp/orc.json | python -c "import json,sys; d=json.load(sys.stdin); print('OK' if 'id' in d else d)"
```

Expected: `OK`

- [ ] **Step 7: Activate the workflow**

```bash
# Git Bash
curl -s -X POST "http://localhost:5679/api/v1/workflows/$WF_ID/activate" \
  -H "X-N8N-API-KEY: $N8N_API_KEY" | python -c "import json,sys; d=json.load(sys.stdin); print(d.get('active'))"
```

Expected: `True`

- [ ] **Step 8: Test Gap 2 — mock Razorpay webhook**

First reset Prem Kumar to BOUNCED:
```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "UPDATE case_state SET case_status='BOUNCED' WHERE loan_id='LOAN-PK-2024-001';"
```

Send mock Razorpay webhook:
```bash
# Git Bash
curl -s -X POST "http://localhost:5679/webhook/razorpay-payment" \
  -H "Content-Type: application/json" \
  -d '{"body":{"payload":{"payment_link":{"entity":{"id":"plink_test123","reference_id":"LOAN-PK-2024-001-1716800000000"}}}}}'
```

Check DB:
```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "SELECT loan_id, case_status FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
```

Expected: `case_status = COLLECTED`

- [ ] **Step 9: Commit**

```bash
# Git Bash
git add n8n/workflows/00_orchestrator.json
git commit -m "$(cat <<'EOF'
feat: orchestrator — 30min payment wait before voice bot + Razorpay webhook (gaps 1+2)

Gap 1: Insert Wait 30min + DB check + IF between bounce routing and voice bot.
If case is already COLLECTED (paid via Razorpay link), skip to case analysis.
Gap 2: New razorpay-payment webhook path — marks case COLLECTED and triggers
case analysis when customer pays via Razorpay link.

Co-Authored-By: Claude Code <noreply@anthropic.com>
EOF
)"
```

---

## Task 2: Bounce Detection — Gap 3

**Files:**
- Modify: `n8n/workflows/03_wf_bounce_detection.json`

### Gap 3: Save payment_link_id + add error check for failed link creation

Current flow: `Create Payment Link` → `Send Bounce Alert SMS` → `Save Payment Link`
New flow: `Create Payment Link` → `IF Link Created?` → YES: `Send Bounce Alert SMS` → `Save Payment Link + ID` / NO: `Log Link Failure` (end)

The `Create Payment Link` code node already returns `{ short_url, payment_link_id }`. We need to add `continueOnFail: true` to the code node, add an IF check, and update the save query.

- [ ] **Step 1: Add continueOnFail to Create Payment Link node**

In `n8n/workflows/03_wf_bounce_detection.json`, find the node `"name": "Create Payment Link"` and add `"continueOnFail": true` as a top-level field on that node object:

```json
{
  "id": "c3d4e5f6-0003-0003-0003-000000000005",
  "name": "Create Payment Link",
  "type": "n8n-nodes-base.code",
  "typeVersion": 2,
  "continueOnFail": true,
  "position": [940, 420],
  ...
}
```

- [ ] **Step 2: Add IF node and Log Failure node**

In the `"nodes"` array add:

```json
{
  "id": "gap3-if-001",
  "name": "IF Link Created?",
  "type": "n8n-nodes-base.if",
  "typeVersion": 2.2,
  "position": [1170, 420],
  "parameters": {
    "conditions": {
      "options": { "caseSensitive": false },
      "conditions": [
        {
          "leftValue": "={{ $json.short_url }}",
          "rightValue": "",
          "operator": { "type": "string", "operation": "isNotEmpty" }
        }
      ],
      "combinator": "and"
    }
  }
},
{
  "id": "gap3-set-001",
  "name": "Log Link Failure",
  "type": "n8n-nodes-base.set",
  "typeVersion": 3.4,
  "position": [1400, 540],
  "parameters": {
    "mode": "manual",
    "assignments": {
      "assignments": [
        {
          "id": "1",
          "name": "error_note",
          "value": "Razorpay link creation failed for {{ $('Parse NACH Return').item.json.loan_id }} at {{ $now }}",
          "type": "string"
        }
      ]
    },
    "options": {}
  }
}
```

- [ ] **Step 3: Update Save Payment Link query to include payment_link_id**

Find the node `"name": "Save Payment Link"` and change the `"query"` parameter to:

```sql
UPDATE case_state SET payment_link_url = '{{ $('Create Payment Link').item.json.short_url }}', payment_link_id = '{{ $('Create Payment Link').item.json.payment_link_id }}', payment_link_expiry = now() + interval '24 hours', updated_at = now() WHERE loan_id = '{{ $('Parse NACH Return').item.json.loan_id }}'
```

- [ ] **Step 4: Rewire connections**

In `"connections"`, the current `Create Payment Link → Send Bounce Alert SMS` direct link must be replaced with IF gating:

```json
"Create Payment Link": {
  "main": [[{"node": "IF Link Created?", "type": "main", "index": 0}]]
},
"IF Link Created?": {
  "main": [
    [{"node": "Send Bounce Alert SMS", "type": "main", "index": 0}],
    [{"node": "Log Link Failure", "type": "main", "index": 0}]
  ]
}
```

`Send Bounce Alert SMS → Save Payment Link` connection stays unchanged.

- [ ] **Step 5: Import wf_bounce_detection**

```bash
# Git Bash
N8N_API_KEY=$(grep '^N8N_API_KEY=' .env | cut -d'=' -f2-)
EXISTING=$(curl -s "http://localhost:5679/api/v1/workflows?limit=250" -H "X-N8N-API-KEY: $N8N_API_KEY")
WF_ID=$(python -c "import json; data=json.loads('''$EXISTING'''); items=data.get('data',data) if isinstance(data,dict) else data; [print(w['id']) for w in items if w.get('name')=='wf_bounce_detection']")
python -c "
import json
with open('n8n/workflows/03_wf_bounce_detection.json') as f:
    wf = json.load(f)
wf.pop('tags', None); wf.pop('staticData', None)
print(json.dumps(wf))
" > /tmp/bd.json
curl -s -X PUT "http://localhost:5679/api/v1/workflows/$WF_ID" \
  -H "X-N8N-API-KEY: $N8N_API_KEY" \
  -H "Content-Type: application/json" \
  -d @/tmp/bd.json | python -c "import json,sys; d=json.load(sys.stdin); print('OK' if 'id' in d else d)"
```

Expected: `OK`

- [ ] **Step 6: Test — verify both payment_link_url and payment_link_id are saved**

Reset case and trigger bounce:
```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "DELETE FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
curl -s -X POST "http://localhost:5679/webhook/nach-bounce" \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","return_code":"RTRN-005","return_reason":"Technical failure","amount":12400}'
sleep 3
docker compose exec postgres psql -U n8n -d n8n -c "SELECT loan_id, payment_link_url, payment_link_id FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
```

Expected: both `payment_link_url` and `payment_link_id` are non-null.

- [ ] **Step 7: Commit**

```bash
# Git Bash
git add n8n/workflows/03_wf_bounce_detection.json
git commit -m "$(cat <<'EOF'
feat: bounce detection — save payment_link_id + error check on link creation (gap 3)

Add IF node after Create Payment Link to check if short_url was returned.
On success: save both payment_link_url and payment_link_id to case_state.
On failure: log the error, workflow continues without crashing.

Co-Authored-By: Claude Code <noreply@anthropic.com>
EOF
)"
```

---

## Task 3: Field Collection — Gaps 4 + 5

**Files:**
- Modify: `n8n/workflows/07_wf_field_collection.json`

### Gap 5: Replace fake HTTP Request with WhatsApp to field agent
### Gap 4: Add Razorpay payment link + WhatsApp to customer on dispatch

Current flow (main path): `Build Dispatch Brief` → `Push to Field Agent App` → (dead end — no connections)

New flow (main path):
```
Build Dispatch Brief
  → WhatsApp to Field Agent        (Gap 5 — replaces Push to Field Agent App)
  → Create Dispatch Payment Link   (Gap 4 — new)
  → Send Customer Dispatch WhatsApp (Gap 4 — new)
  → (end of dispatch path)
```

The `Field Collected Webhook` path is unchanged.

- [ ] **Step 1: Update Build Dispatch Brief to pass through all needed fields**

Find the node `"name": "Build Dispatch Brief"` and update `assignments` to also forward `customer_phone`, `customer_whatsapp`, `field_agent_name`:

```json
"parameters": {
  "mode": "manual",
  "assignments": {
    "assignments": [
      {"id": "1", "name": "loan_id", "value": "={{ $json.loan_id }}", "type": "string"},
      {"id": "2", "name": "customer_name", "value": "={{ $json.customer_name }}", "type": "string"},
      {"id": "3", "name": "emi_amount", "value": "={{ $json.emi_amount }}", "type": "string"},
      {"id": "4", "name": "customer_phone", "value": "={{ $json.customer_phone }}", "type": "string"},
      {"id": "5", "name": "customer_whatsapp", "value": "={{ $json.customer_whatsapp }}", "type": "string"},
      {"id": "6", "name": "field_agent_name", "value": "={{ $json.field_agent_name }}", "type": "string"}
    ]
  },
  "options": {}
}
```

- [ ] **Step 2: Replace Push to Field Agent App node**

Find the node `"name": "Push to Field Agent App"` and replace its entire object with:

```json
{
  "id": "b2c3d4e5-0007-0007-0007-000000000010",
  "name": "WhatsApp to Field Agent",
  "type": "n8n-nodes-base.twilio",
  "typeVersion": 1,
  "position": [940, 300],
  "parameters": {
    "operation": "send",
    "from": "=whatsapp:{{ $env.TWILIO_PHONE_NUMBER }}",
    "to": "=whatsapp:REPLACE_WITH_FIELD_AGENT_PHONE",
    "message": "=Dispatch: {{ $json.customer_name }}, collect ₹{{ $json.emi_amount }}. Phone: {{ $json.customer_phone }}. Reason: account seized. Loan: {{ $json.loan_id }}"
  },
  "credentials": {
    "twilioApi": {
      "id": "2",
      "name": "Collections Twilio"
    }
  },
  "onError": "continueRegularOutput"
}
```

- [ ] **Step 3: Add Create Dispatch Payment Link node**

In the `"nodes"` array add:

```json
{
  "id": "gap4-code-001",
  "name": "Create Dispatch Payment Link",
  "type": "n8n-nodes-base.code",
  "typeVersion": 2,
  "continueOnFail": true,
  "position": [1170, 300],
  "parameters": {
    "jsCode": "const https = require('https');\nconst data = $('Build Dispatch Brief').item.json;\nconst keyId = $env.RAZORPAY_KEY_ID;\nconst keySecret = $env.RAZORPAY_KEY_SECRET;\n\nif (!keyId || !keySecret) {\n  return [{ json: { short_url: null, dispatch_link_error: 'No Razorpay keys' } }];\n}\n\nconst payload = JSON.stringify({\n  amount: Math.round(parseFloat(data.emi_amount) * 100),\n  currency: 'INR',\n  reference_id: data.loan_id + '-dispatch-' + Date.now(),\n  description: 'EMI payment — ' + data.loan_id,\n  notify: { sms: false },\n  reminder_enable: false\n});\nconst auth = 'Basic ' + Buffer.from(keyId + ':' + keySecret).toString('base64');\n\nconst result = await new Promise((resolve, reject) => {\n  const req = https.request({\n    hostname: 'api.razorpay.com',\n    path: '/v1/payment_links/',\n    method: 'POST',\n    headers: {\n      'Content-Type': 'application/json',\n      'Authorization': auth,\n      'Content-Length': Buffer.byteLength(payload)\n    }\n  }, (res) => {\n    const chunks = [];\n    res.on('data', c => chunks.push(c));\n    res.on('end', () => {\n      try { resolve({ status: res.statusCode, body: JSON.parse(Buffer.concat(chunks).toString()) }); }\n      catch(e) { resolve({ status: res.statusCode, body: {} }); }\n    });\n  });\n  req.on('error', reject);\n  req.end(payload);\n});\n\nconst link = result.body.short_url || null;\nreturn [{ json: { short_url: link, loan_id: data.loan_id, customer_name: data.customer_name, emi_amount: data.emi_amount, customer_whatsapp: data.customer_whatsapp, field_agent_name: data.field_agent_name } }];"
  }
}
```

- [ ] **Step 4: Add Send Customer Dispatch WhatsApp node**

```json
{
  "id": "gap4-wa-001",
  "name": "Send Customer Dispatch WhatsApp",
  "type": "n8n-nodes-base.twilio",
  "typeVersion": 1,
  "position": [1400, 300],
  "parameters": {
    "operation": "send",
    "from": "=whatsapp:{{ $env.TWILIO_PHONE_NUMBER }}",
    "to": "=whatsapp:{{ $json.customer_whatsapp }}",
    "message": "=Our agent {{ $json.field_agent_name }} is on the way to collect your EMI of ₹{{ $json.emi_amount }}. You can also pay online before they arrive: {{ $json.short_url || 'link unavailable' }} — Collections Team"
  },
  "credentials": {
    "twilioApi": {
      "id": "2",
      "name": "Collections Twilio"
    }
  },
  "onError": "continueRegularOutput"
}
```

- [ ] **Step 5: Rewire connections**

Find `"Build Dispatch Brief"` in connections and change it to point to `WhatsApp to Field Agent`:

```json
"Build Dispatch Brief": {
  "main": [[{"node": "WhatsApp to Field Agent", "type": "main", "index": 0}]]
},
"WhatsApp to Field Agent": {
  "main": [[{"node": "Create Dispatch Payment Link", "type": "main", "index": 0}]]
},
"Create Dispatch Payment Link": {
  "main": [[{"node": "Send Customer Dispatch WhatsApp", "type": "main", "index": 0}]]
}
```

Remove the old empty `"Push to Field Agent App": {}` entry if present.

- [ ] **Step 6: Import wf_field_collection**

```bash
# Git Bash
N8N_API_KEY=$(grep '^N8N_API_KEY=' .env | cut -d'=' -f2-)
EXISTING=$(curl -s "http://localhost:5679/api/v1/workflows?limit=250" -H "X-N8N-API-KEY: $N8N_API_KEY")
WF_ID=$(python -c "import json; data=json.loads('''$EXISTING'''); items=data.get('data',data) if isinstance(data,dict) else data; [print(w['id']) for w in items if w.get('name')=='wf_field_collection']")
python -c "
import json
with open('n8n/workflows/07_wf_field_collection.json') as f:
    wf = json.load(f)
wf.pop('tags', None); wf.pop('staticData', None)
print(json.dumps(wf))
" > /tmp/fc.json
curl -s -X PUT "http://localhost:5679/api/v1/workflows/$WF_ID" \
  -H "X-N8N-API-KEY: $N8N_API_KEY" \
  -H "Content-Type: application/json" \
  -d @/tmp/fc.json | python -c "import json,sys; d=json.load(sys.stdin); print('OK' if 'id' in d else d)"
```

Expected: `OK`

- [ ] **Step 7: Test — trigger field recommend and verify WhatsApp dispatch messages**

```bash
# Git Bash — set case to OCR_CONFIRMED first
docker compose exec postgres psql -U n8n -d n8n -c "UPDATE case_state SET case_status='OCR_CONFIRMED', field_agent_name='Ramesh', customer_whatsapp=customer_phone WHERE loan_id='LOAN-PK-2024-001';"

# Trigger field recommend (which chains into field collection)
curl -s -X POST "http://localhost:5679/webhook/orchestrator/nach-bounce" \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001"}'
```

Check n8n executions UI — confirm `wf_field_collection` ran and `WhatsApp to Field Agent` + `Create Dispatch Payment Link` + `Send Customer Dispatch WhatsApp` all have green ticks.

- [ ] **Step 8: Commit**

```bash
# Git Bash
git add n8n/workflows/07_wf_field_collection.json
git commit -m "$(cat <<'EOF'
feat: field collection — WhatsApp field agent dispatch + customer payment link (gaps 4+5)

Gap 5: Replace fake http://field-agent-app-backend URL with WhatsApp to field
agent using REPLACE_WITH_FIELD_AGENT_PHONE placeholder.
Gap 4: After dispatch, create Razorpay link and send customer WhatsApp:
"Our agent is on the way — pay online before they arrive: {link}".

Co-Authored-By: Claude Code <noreply@anthropic.com>
EOF
)"
```

---

## Task 4: Voice Bot — Gap 6

**Files:**
- Modify: `n8n/workflows/04_wf_voice_bot_bounce.json`

### Gap 6: Retry voice call on no-answer, escalate to field after 3 failures

Insert after `Place Bounce Discovery Call` (currently goes to `Log Call Initiated`):

```
Place Bounce Discovery Call
  → IF No Answer?
      FALSE (answered) → Log Call Initiated (existing)
      TRUE  →
        Increment Call Attempts
        → IF Attempts < 3?
            TRUE  → Wait 2 Hours → Retry via Orchestrator Webhook (end)
            FALSE → Escalate to Field Recommend (end)
```

Also update `Get Bounced Cases` query to skip cases with 3+ failed attempts.

- [ ] **Step 1: Update Get Bounced Cases to exclude exhausted cases**

Find the node `"name": "Get Bounced Cases"` and update the query to add an attempt filter:

```sql
SELECT c.id as case_id, c.loan_id, c.customer_name, c.customer_phone, c.emi_amount, c.nach_return_code FROM case_state c WHERE c.case_status = 'BOUNCED' AND c.bounce_date::date = CURRENT_DATE - 1 AND COALESCE(c.voice_call_attempts, 0) < 3
```

- [ ] **Step 2: Add 5 new nodes**

In the `"nodes"` array add:

```json
{
  "id": "gap6-if-001",
  "name": "IF No Answer?",
  "type": "n8n-nodes-base.if",
  "typeVersion": 2.2,
  "position": [940, 180],
  "parameters": {
    "conditions": {
      "options": { "caseSensitive": false },
      "conditions": [
        {
          "leftValue": "={{ $json.status }}",
          "rightValue": "in-progress",
          "operator": { "type": "string", "operation": "notEquals" }
        }
      ],
      "combinator": "and"
    }
  }
},
{
  "id": "gap6-pg-001",
  "name": "Increment Call Attempts",
  "type": "n8n-nodes-base.postgres",
  "typeVersion": 2.5,
  "position": [1170, 100],
  "parameters": {
    "operation": "executeQuery",
    "query": "UPDATE case_state SET voice_call_attempts = COALESCE(voice_call_attempts, 0) + 1, updated_at = now() WHERE loan_id = '{{ $('Get Bounced Cases').item.json.loan_id }}' RETURNING loan_id, voice_call_attempts"
  },
  "credentials": {
    "postgres": {
      "id": "1",
      "name": "Collections Postgres"
    }
  }
},
{
  "id": "gap6-if-002",
  "name": "IF Attempts < 3?",
  "type": "n8n-nodes-base.if",
  "typeVersion": 2.2,
  "position": [1400, 100],
  "parameters": {
    "conditions": {
      "options": { "caseSensitive": false },
      "conditions": [
        {
          "leftValue": "={{ $json.voice_call_attempts }}",
          "rightValue": 3,
          "operator": { "type": "number", "operation": "lt" }
        }
      ],
      "combinator": "and"
    }
  }
},
{
  "id": "gap6-wait-001",
  "name": "Wait 2 Hours Before Retry",
  "type": "n8n-nodes-base.wait",
  "typeVersion": 1.1,
  "position": [1630, 60],
  "parameters": {
    "resume": "timeInterval",
    "amount": 2,
    "unit": "hours"
  }
},
{
  "id": "gap6-http-001",
  "name": "Retry via Orchestrator",
  "type": "n8n-nodes-base.httpRequest",
  "typeVersion": 4.2,
  "position": [1860, 60],
  "parameters": {
    "method": "POST",
    "url": "={{ $vars.WEBHOOK_URL }}/webhook/orchestrator/nach-bounce",
    "sendBody": true,
    "contentType": "json",
    "body": "={{ JSON.stringify({ loan_id: $('Get Bounced Cases').item.json.loan_id }) }}",
    "options": {}
  }
},
{
  "id": "gap6-wf-001",
  "name": "Escalate to Field Recommend",
  "type": "n8n-nodes-base.executeWorkflow",
  "typeVersion": 1.2,
  "position": [1630, 160],
  "parameters": {
    "source": "database",
    "workflowId": {
      "__rl": true,
      "value": "tmWaX2dsOl8EpCUg",
      "mode": "id"
    },
    "options": {
      "waitForSubWorkflow": false
    },
    "workflowInputs": {
      "mappingMode": "defineBelow",
      "value": {
        "loan_id": "={{ $('Get Bounced Cases').item.json.loan_id }}"
      }
    }
  }
}
```

> **Note:** `tmWaX2dsOl8EpCUg` is the live n8n ID for wf_field_recommend from todo.md. If this workflow was re-imported since last session, run `python scripts/fix_workflow_ids.py` to update it.

- [ ] **Step 3: Rewire connections**

`Place Bounce Discovery Call` currently connects to `Log Call Initiated`. Change to connect to `IF No Answer?`. Then wire the new nodes:

```json
"Place Bounce Discovery Call": {
  "main": [[{"node": "IF No Answer?", "type": "main", "index": 0}]]
},
"IF No Answer?": {
  "main": [
    [{"node": "Log Call Initiated", "type": "main", "index": 0}],
    [{"node": "Increment Call Attempts", "type": "main", "index": 0}]
  ]
},
"Increment Call Attempts": {
  "main": [[{"node": "IF Attempts < 3?", "type": "main", "index": 0}]]
},
"IF Attempts < 3?": {
  "main": [
    [{"node": "Wait 2 Hours Before Retry", "type": "main", "index": 0}],
    [{"node": "Escalate to Field Recommend", "type": "main", "index": 0}]
  ]
},
"Wait 2 Hours Before Retry": {
  "main": [[{"node": "Retry via Orchestrator", "type": "main", "index": 0}]]
}
```

- [ ] **Step 4: Import wf_voice_bot_bounce**

```bash
# Git Bash
N8N_API_KEY=$(grep '^N8N_API_KEY=' .env | cut -d'=' -f2-)
EXISTING=$(curl -s "http://localhost:5679/api/v1/workflows?limit=250" -H "X-N8N-API-KEY: $N8N_API_KEY")
WF_ID=$(python -c "import json; data=json.loads('''$EXISTING'''); items=data.get('data',data) if isinstance(data,dict) else data; [print(w['id']) for w in items if w.get('name')=='wf_voice_bot_bounce']")
python -c "
import json
with open('n8n/workflows/04_wf_voice_bot_bounce.json') as f:
    wf = json.load(f)
wf.pop('tags', None); wf.pop('staticData', None)
print(json.dumps(wf))
" > /tmp/vb.json
curl -s -X PUT "http://localhost:5679/api/v1/workflows/$WF_ID" \
  -H "X-N8N-API-KEY: $N8N_API_KEY" \
  -H "Content-Type: application/json" \
  -d @/tmp/vb.json | python -c "import json,sys; d=json.load(sys.stdin); print('OK' if 'id' in d else d)"
```

- [ ] **Step 5: Test — verify voice_call_attempts increments on no-answer**

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "UPDATE case_state SET case_status='BOUNCED', bounce_date=CURRENT_DATE-1, voice_call_attempts=0 WHERE loan_id='LOAN-PK-2024-001';"
```

In n8n UI, manually execute `wf_voice_bot_bounce` with input `{"loan_id":"LOAN-PK-2024-001"}`. Check executions — if `Place Bounce Discovery Call` returns a status that is NOT `in-progress`, `Increment Call Attempts` should fire and DB should show `voice_call_attempts = 1`.

```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "SELECT loan_id, voice_call_attempts FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
```

- [ ] **Step 6: Commit**

```bash
# Git Bash
git add n8n/workflows/04_wf_voice_bot_bounce.json
git commit -m "$(cat <<'EOF'
feat: voice bot — retry on no-answer (max 3x), escalate to field after 3 failures (gap 6)

After Place Bounce Discovery Call: if status is not in-progress (no-answer/busy/failed),
increment voice_call_attempts. If < 3: wait 2h then retry via orchestrator.
If >= 3: call wf_field_recommend directly to skip voice/OCR path.
Get Bounced Cases now excludes cases with 3+ failed attempts.

Co-Authored-By: Claude Code <noreply@anthropic.com>
EOF
)"
```

---

## Task 5: Next Cycle Monitor — Gap 7

**Files:**
- Modify: `n8n/workflows/10_wf_next_cycle_monitor.json`
- Modify: `frontend/src/pages/CaseDetail.tsx`
- Modify: `backend/routers/actions.py`

### Gap 7: Add manual trigger + frontend button

The workflow needs a webhook trigger that the frontend can hit to run the daily check on demand. Add a webhook at path `trigger-next-cycle` wired to `Get Next Cycle Cases`.

- [ ] **Step 1: Add webhook trigger node to next cycle monitor**

In `n8n/workflows/10_wf_next_cycle_monitor.json`, add to the `"nodes"` array:

```json
{
  "id": "gap7-webhook-001",
  "name": "Manual NACH Check Trigger",
  "type": "n8n-nodes-base.webhook",
  "typeVersion": 2,
  "position": [250, 380],
  "parameters": {
    "httpMethod": "POST",
    "path": "trigger-next-cycle",
    "responseMode": "lastNode",
    "options": {}
  }
}
```

- [ ] **Step 2: Add connection for the new trigger**

In `"connections"` add:

```json
"Manual NACH Check Trigger": {
  "main": [[{"node": "Get Next Cycle Cases", "type": "main", "index": 0}]]
}
```

- [ ] **Step 3: Import wf_next_cycle_monitor**

```bash
# Git Bash
N8N_API_KEY=$(grep '^N8N_API_KEY=' .env | cut -d'=' -f2-)
EXISTING=$(curl -s "http://localhost:5679/api/v1/workflows?limit=250" -H "X-N8N-API-KEY: $N8N_API_KEY")
WF_ID=$(python -c "import json; data=json.loads('''$EXISTING'''); items=data.get('data',data) if isinstance(data,dict) else data; [print(w['id']) for w in items if w.get('name')=='wf_next_cycle_monitor']")
python -c "
import json
with open('n8n/workflows/10_wf_next_cycle_monitor.json') as f:
    wf = json.load(f)
wf.pop('tags', None); wf.pop('staticData', None)
print(json.dumps(wf))
" > /tmp/nc.json
curl -s -X PUT "http://localhost:5679/api/v1/workflows/$WF_ID" \
  -H "X-N8N-API-KEY: $N8N_API_KEY" \
  -H "Content-Type: application/json" \
  -d @/tmp/nc.json | python -c "import json,sys; d=json.load(sys.stdin); print('OK' if 'id' in d else d)"
```

- [ ] **Step 4: Add backend trigger-next-cycle endpoint**

In `backend/routers/actions.py`, add after the `submit_emandate` function:

```python
@router.post("/cases/{loan_id}/trigger-next-cycle")
async def trigger_next_cycle(loan_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT case_status FROM case_state WHERE loan_id = $1", loan_id
        )
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")
    if row["case_status"] != "NEXT_CYCLE":
        raise HTTPException(
            status_code=400,
            detail=f"Case is '{row['case_status']}' — trigger-next-cycle only works for NEXT_CYCLE cases"
        )
    try:
        result = await post_n8n_webhook("trigger-next-cycle", {})
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
```

- [ ] **Step 5: Test backend endpoint manually**

First set a case to NEXT_CYCLE:
```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "UPDATE case_state SET case_status='NEXT_CYCLE' WHERE loan_id='LOAN-PK-2024-001';"
```

```bash
# Git Bash
curl -s -X POST "http://localhost:8000/api/cases/LOAN-PK-2024-001/trigger-next-cycle" | python -c "import json,sys; print(json.load(sys.stdin))"
```

Expected: `{'success': True, 'result': ...}`. Also verify n8n executions show `wf_next_cycle_monitor` ran.

- [ ] **Step 6: Add "Trigger NACH Check" button to CaseDetail**

In `frontend/src/pages/CaseDetail.tsx`, add the import at the top:

```typescript
import { useState } from 'react'
import { Button } from '@heroui/react'
```

Then find the breadcrumb/status header area and add, immediately after the breadcrumb `<div>`:

```typescript
{c.case_status === 'NEXT_CYCLE' && (
  <NachCheckButton loanId={c.loan_id} />
)}
```

Add the `NachCheckButton` component at the top of the file (before `CaseDetail`):

```typescript
function NachCheckButton({ loanId }: { loanId: string }) {
  const [loading, setLoading] = useState(false)
  const [done, setDone] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  async function handleClick() {
    setLoading(true); setErr(null)
    try {
      await apiFetch(`/api/cases/${loanId}/trigger-next-cycle`, { method: 'POST' })
      setDone(true)
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mb-4 flex items-center gap-3">
      <Button
        onPress={handleClick}
        isLoading={loading}
        isDisabled={done}
        variant="bordered"
        size="sm"
        className="border-accent text-accent"
      >
        {done ? 'NACH Check Triggered ✓' : 'Trigger NACH Check'}
      </Button>
      {err && <span className="text-xs text-danger">{err}</span>}
    </div>
  )
}
```

- [ ] **Step 7: Restart backend container to pick up code change**

```bash
# Git Bash
docker compose restart backend
```

- [ ] **Step 8: Test in browser**

Open `http://localhost:5173`, find a case in `NEXT_CYCLE` status, open its detail page. The "Trigger NACH Check" button should appear. Click it — it should show a spinner, then "NACH Check Triggered ✓". Check n8n executions UI to confirm `wf_next_cycle_monitor` ran.

- [ ] **Step 9: Commit**

```bash
# Git Bash
git add n8n/workflows/10_wf_next_cycle_monitor.json backend/routers/actions.py frontend/src/pages/CaseDetail.tsx
git commit -m "$(cat <<'EOF'
feat: next cycle — manual trigger webhook + dashboard button (gap 7)

Add POST /webhook/trigger-next-cycle to wf_next_cycle_monitor wired to
Get Next Cycle Cases (bypasses the Set NEXT CYCLE path).
Add POST /api/cases/{loan_id}/trigger-next-cycle backend endpoint.
Add "Trigger NACH Check" button in CaseDetail for NEXT_CYCLE cases.

Co-Authored-By: Claude Code <noreply@anthropic.com>
EOF
)"
```

---

## Task 6: Tele-caller Call Button — Gap 8

**Files:**
- Modify: `docker-compose.yml`
- Modify: `backend/routers/actions.py`
- Modify: `frontend/src/pages/TeleCaller.tsx`

### Gap 8: Add "Call Customer" button to tele-caller dashboard

- [ ] **Step 1: Add Twilio and WEBHOOK_URL env vars to backend in docker-compose.yml**

In `docker-compose.yml`, find the `backend:` service `environment:` block and add:

```yaml
      TWILIO_ACCOUNT_SID: ${TWILIO_ACCOUNT_SID}
      TWILIO_AUTH_TOKEN: ${TWILIO_AUTH_TOKEN}
      TWILIO_PHONE_NUMBER: ${TWILIO_PHONE_NUMBER}
      WEBHOOK_URL: ${WEBHOOK_URL}
```

- [ ] **Step 2: Add call-customer endpoint to backend**

In `backend/routers/actions.py`, add `import os` and `import httpx` at the top of the file (httpx is already in requirements — check with `grep httpx backend/requirements.txt`).

Then add the endpoint after `trigger_next_cycle`:

```python
@router.post("/cases/{loan_id}/call-customer")
async def call_customer(loan_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT customer_phone, customer_name FROM case_state WHERE loan_id = $1", loan_id
        )
    if not row:
        raise HTTPException(status_code=404, detail="Case not found")

    account_sid = os.environ.get("TWILIO_ACCOUNT_SID", "")
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN", "")
    from_number = os.environ.get("TWILIO_PHONE_NUMBER", "")
    webhook_url = os.environ.get("WEBHOOK_URL", "")

    if not all([account_sid, auth_token, from_number, webhook_url]):
        raise HTTPException(status_code=500, detail="Twilio env vars not configured in backend")

    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Calls.json",
            auth=(account_sid, auth_token),
            data={
                "To": row["customer_phone"],
                "From": from_number,
                "Url": f"{webhook_url}/webhook/twiml/pre-due",
            },
        )

    if r.status_code not in (200, 201):
        raise HTTPException(status_code=502, detail=f"Twilio error {r.status_code}: {r.text}")

    call_data = r.json()
    return {"call_sid": call_data["sid"], "status": call_data["status"], "to": row["customer_phone"]}
```

- [ ] **Step 3: Verify httpx is in backend requirements**

```bash
# WSL
grep httpx ./backend/requirements.txt
```

If not present, add `httpx==0.27.0` to `backend/requirements.txt` and rebuild:
```bash
# Git Bash
docker compose build backend && docker compose up -d backend
```

- [ ] **Step 4: Restart backend**

```bash
# Git Bash
docker compose restart backend
```

- [ ] **Step 5: Test backend endpoint**

```bash
# Git Bash
curl -s -X POST "http://localhost:8000/api/cases/LOAN-PK-2024-001/call-customer" | python -c "import json,sys; d=json.load(sys.stdin); print(d)"
```

Expected: `{'call_sid': 'CA...', 'status': 'queued', 'to': '+91...'}`
If Twilio creds not set: `{'detail': 'Twilio env vars not configured in backend'}`

- [ ] **Step 6: Add "Call Customer" button to TeleCaller.tsx**

In `frontend/src/pages/TeleCaller.tsx`, add a `callState` variable alongside existing state:

```typescript
const [callState, setCallState] = useState<'idle' | 'calling' | 'called' | 'error'>('idle')
const [callError, setCallError] = useState<string | null>(null)
```

Add a `handleCall` function before `handleSubmit`:

```typescript
async function handleCall() {
  setCallState('calling'); setCallError(null)
  try {
    await apiFetch(`/api/cases/${loanId}/call-customer`, { method: 'POST' })
    setCallState('called')
  } catch (e) {
    setCallState('error')
    setCallError(e instanceof Error ? e.message : 'Call failed')
  }
}
```

In the JSX, inside the `<div className="border-t border-border pt-4">` block, before the `{alreadySubmitted || submitted ? ... : <form ...>}` conditional, add:

```typescript
<div className="mb-5 pb-5 border-b border-border">
  <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-3">Step 1 — Call Customer</p>
  <Button
    onPress={handleCall}
    isLoading={callState === 'calling'}
    isDisabled={callState === 'called'}
    variant="bordered"
    size="sm"
    className="border-accent text-accent w-full"
  >
    {callState === 'called' ? 'Call Initiated ✓' : 'Call Customer'}
  </Button>
  {callState === 'error' && <p className="text-xs text-danger mt-2">{callError}</p>}
</div>
```

- [ ] **Step 7: Test in browser**

Open `http://localhost:5173`, navigate to TeleCaller page for a case (`/tele-caller/LOAN-PK-2024-001`). The "Call Customer" button should appear above the e-mandate form. Click it — spinner → "Call Initiated ✓". Verify in Twilio dashboard that a call was placed.

- [ ] **Step 8: Commit**

```bash
# Git Bash
git add docker-compose.yml backend/routers/actions.py frontend/src/pages/TeleCaller.tsx
git commit -m "$(cat <<'EOF'
feat: tele-caller — Call Customer button + backend Twilio endpoint (gap 8)

Add POST /api/cases/{loan_id}/call-customer backend endpoint: reads customer_phone
from DB and places Twilio outbound call. Add Twilio env vars to backend service
in docker-compose. Add "Call Customer" button to TeleCaller page showing
idle/calling/called/error states.

Co-Authored-By: Claude Code <noreply@anthropic.com>
EOF
)"
```

---

## Task 7: ngrok URL Update Script — Gap 9

**Files:**
- Create: `scripts/update_ngrok_url.py`

### Gap 9: One-shot script to update ngrok URL in n8n + print Twilio/Razorpay steps

- [ ] **Step 1: Create scripts/update_ngrok_url.py**

```python
"""
update_ngrok_url.py

Updates the n8n WEBHOOK_URL variable when the ngrok URL changes on restart.
Prints the manual steps needed for Twilio and Razorpay.

Run from repo root:
  PowerShell: python scripts/update_ngrok_url.py https://<new-ngrok-url>
"""

import json
import os
import sys
import urllib.request
import urllib.error

N8N_URL = "http://localhost:5679"
VARIABLE_NAME = "WEBHOOK_URL"


def load_env(path=".env"):
    env = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, v = line.partition("=")
                    env[k.strip()] = v.strip()
    except FileNotFoundError:
        pass
    return env


def n8n_request(method, path, body=None, api_key=""):
    url = f"{N8N_URL}{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "X-N8N-API-KEY": api_key,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, {}


def update_via_api(new_url, api_key):
    status, data = n8n_request("GET", "/api/v1/variables?limit=100", api_key=api_key)
    if status == 403:
        return False, "API returned 403 (community edition)"
    if status != 200:
        return False, f"GET variables returned HTTP {status}"

    items = data.get("data", [])
    var = next((v for v in items if v.get("key") == VARIABLE_NAME), None)
    if not var:
        return False, f"Variable '{VARIABLE_NAME}' not found in n8n"

    var_id = var["id"]
    status, _ = n8n_request(
        "PATCH",
        f"/api/v1/variables/{var_id}",
        body={"key": VARIABLE_NAME, "value": new_url},
        api_key=api_key,
    )
    if status in (200, 204):
        return True, None
    return False, f"PATCH returned HTTP {status}"


def update_via_postgres(new_url, env):
    """Fallback: update the n8n variables table directly via psql."""
    user = env.get("POSTGRES_USER", "n8n")
    sql = f"UPDATE variables SET value = '{new_url}' WHERE key = '{VARIABLE_NAME}';"
    cmd = f'docker compose exec -T postgres psql -U {user} -d n8n -c "{sql}"'
    result = os.system(cmd)
    return result == 0


def main():
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        print("Usage: python scripts/update_ngrok_url.py https://<new-ngrok-url>")
        print("Example: python scripts/update_ngrok_url.py https://abc123.ngrok.io")
        sys.exit(1)

    new_url = sys.argv[1].rstrip("/")
    env = load_env()
    api_key = env.get("N8N_API_KEY", "")

    print(f"\nUpdating WEBHOOK_URL to: {new_url}\n")

    # Try n8n API first
    ok, err = update_via_api(new_url, api_key)
    if ok:
        print("✓ n8n WEBHOOK_URL updated via API")
    else:
        print(f"  API method failed ({err}), trying Postgres fallback...")
        if update_via_postgres(new_url, env):
            print("✓ n8n WEBHOOK_URL updated via Postgres")
        else:
            print("✗ Failed to update n8n WEBHOOK_URL — update manually in n8n UI → Settings → Variables")

    print(f"""
Manual steps required:

📱 Twilio — update sandbox inbound URL:
   Go to: https://console.twilio.com → Messaging → Try it out → Send a WhatsApp message
   Set "When a message comes in" to:
   {new_url}/webhook/whatsapp-inbound

💳 Razorpay — update webhook URL:
   Go to: https://dashboard.razorpay.com → Settings → Webhooks
   Update URL to:
   {new_url}/webhook/razorpay-payment
   (event: payment_link.paid)
""")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Test the script**

```bash
# PowerShell — from repo root
python scripts/update_ngrok_url.py https://test-abc123.ngrok.io
```

Expected output:
```
Updating WEBHOOK_URL to: https://test-abc123.ngrok.io

✓ n8n WEBHOOK_URL updated via API  (or via Postgres)

Manual steps required:
...
```

Verify DB was updated:
```bash
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "SELECT key, value FROM variables WHERE key='WEBHOOK_URL';"
```

Expected: `WEBHOOK_URL | https://test-abc123.ngrok.io`

- [ ] **Step 3: Commit**

```bash
# Git Bash
git add scripts/update_ngrok_url.py
git commit -m "$(cat <<'EOF'
feat: add update_ngrok_url.py script — one-shot ngrok URL update (gap 9)

Updates n8n WEBHOOK_URL variable via API (falls back to Postgres if 403).
Prints manual Twilio sandbox and Razorpay webhook update instructions.

Usage: python scripts/update_ngrok_url.py https://<new-ngrok-url>

Co-Authored-By: Claude Code <noreply@anthropic.com>
EOF
)"
```

---

## Final Verification — Full E2E Smoke Test

After all 7 tasks are done, run this sequence to confirm no regressions:

```bash
# 0. Reset case
# Git Bash
docker compose exec postgres psql -U n8n -d n8n -c "DELETE FROM case_state WHERE loan_id='LOAN-PK-2024-001';"

# 1. Bounce (expect: SMS sent, payment_link_url + payment_link_id both non-null)
curl -s -X POST "http://localhost:5679/webhook/nach-bounce" \
  -H "Content-Type: application/json" \
  -d '{"loan_id":"LOAN-PK-2024-001","return_code":"RTRN-005","return_reason":"Technical failure","amount":12400}'
sleep 2
docker compose exec postgres psql -U n8n -d n8n -c "SELECT case_status, payment_link_url, payment_link_id FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
# Expected: case_status=BOUNCED, both payment fields non-null

# 2. Mock Razorpay payment (expect: COLLECTED, skips voice bot)
curl -s -X POST "http://localhost:5679/webhook/razorpay-payment" \
  -H "Content-Type: application/json" \
  -d '{"body":{"payload":{"payment_link":{"entity":{"id":"plink_test999","reference_id":"LOAN-PK-2024-001-1716800000000"}}}}}'
sleep 3
docker compose exec postgres psql -U n8n -d n8n -c "SELECT case_status FROM case_state WHERE loan_id='LOAN-PK-2024-001';"
# Expected: COLLECTED or REHAB_ALLOCATED (case analysis triggered)

# 3. Reset to BOUNCED and test voice path (expect: voice_call_attempts increments)
docker compose exec postgres psql -U n8n -d n8n -c "UPDATE case_state SET case_status='BOUNCED', bounce_date=CURRENT_DATE-1, voice_call_attempts=0 WHERE loan_id='LOAN-PK-2024-001';"
# Trigger voice bot directly in n8n UI with {"loan_id":"LOAN-PK-2024-001"}, observe IF No Answer? node

# 4. Test script
# PowerShell
python scripts/update_ngrok_url.py https://smoke-test-url.ngrok.io
```

---

## Post-Import Notes

After re-importing any workflow, run:

```bash
# PowerShell
python scripts/fix_workflow_ids.py
```

Then re-import again with `bash n8n/import.sh` (Git Bash) to push the corrected IDs. Then activate:

```bash
# PowerShell
python scripts/activate_workflows.py
```
