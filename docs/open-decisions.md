# Open Decisions & Issues — Collections Orchestration POC
**Last updated:** 2026-05-20  
**Branch:** `main`  
**For:** Review and input from all collaborators before implementation

> **Historical document (May 2026).** The n8n workflows were repaired in December 2026 (spec:
> `docs/superpowers/specs/2026-12-23-workflow-repair-design.md`). What this file says about `GET` approval links
> (`supervisor-approve`, `field-collected`, `emandate-submitted` with query values), n8n Variables (`$vars.WEBHOOK_URL`,
> `$vars.CASE_ANALYSIS_API_URL`) and the `RecordingUrl = "mock"` shortcut is no longer how it works. Those webhooks are now
> `POST` with JSON and an `x-internal-key` header, settings come from container environment variables, the mock path is gone,
> and the human steps are driven from the dashboard. For the current design read the spec and `README.md`.

Each item below is either a technical decision that needs a second opinion, a known limitation with multiple fix options, or a design question that affects the demo.

---

## 1. AWS Bedrock SigV4 Signing Bug

**Status:** ✅ Fixed — Lambda proxy via API Gateway (Option C)  
**Resolution:** `case-analysis-bedrock` Lambda (Python 3.12, ap-south-1) calls Bedrock using its IAM role. n8n calls the Lambda via `POST /analyze` on API Gateway with an `x-api-key` header — no AWS signing in n8n at all. Lambda deployed via `scripts/deploy_lambda.py`.

**Key gotchas discovered during implementation:**
- n8n Code node sandbox blocks `require('https')` and `require('crypto')` by default → fixed by adding `NODE_FUNCTION_ALLOW_BUILTIN=https,crypto` to docker-compose
- `process.env` is blocked in Code nodes even with `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` → use `$env.VAR_NAME` instead
- n8n credential API only reliably creates `httpHeaderAuth` type → other types (httpBasicAuth, etc.) must be created manually in UI or worked around with env vars

**What happened:**  
n8n's HTTP Request node with AWS credentials derives the SigV4 service name from the URL hostname `bedrock-runtime.ap-south-1.amazonaws.com` → signs as `bedrock-runtime`. But AWS InvokeModel expects the signature service to be `bedrock` (the hostname has `-runtime`, the signing service does not). Error: `"Credential should be scoped to correct service: 'bedrock'"`.

**Decision:** Option C (Lambda proxy) chosen over Option A (manual SigV4 Code node) because it separates AI logic from orchestration and is easier to maintain.

---

## 2. n8n Wait Node Bug — Human-in-the-Loop Flows

**Status:** Wait nodes removed, replaced with two-execution handoff  
**Impact:** Supervisor approval, e-mandate submission, and field collection no longer "pause and wait" — they use separate webhook triggers instead

**What happened:**  
n8n 2.20.6 has a bug with Wait node webhook resumption in sub-workflows called via Execute Workflow. All URL formats tried (`/webhook-waiting/{executionId}/{token}`, suffix-only, etc.) return either `invalid input syntax for type integer: NaN` or `Invalid token`. The execution is never actually resumed.

**Current workaround (two-execution handoff):**
- Execution A: First part runs, sends SMS/notification with an action URL, **ends**
- Action URL hits a regular n8n webhook → Execution B: Second part runs
- Shared state via PostgreSQL

New webhook URLs added:
- `/webhook/supervisor-approve?loan_id=...&supervisor=...` — supervisor clicks from SMS
- `/webhook/field-collected?loan_id=...` — Ramesh's app calls this when cash collected
- `/webhook/emandate-submitted?loan_id=...&bank=...&account_last4=...` — Anjali submits

**Options:**

**A. Keep current two-execution handoff** *(currently implemented)*
- Works reliably, no n8n version dependency
- Actually more robust for long human delays (no paused execution in memory)
- **Con:** Architecture change from original design, Wait nodes appear in diagram but don't actually wait

**B. Upgrade n8n to latest version**
- Wait node behavior may be fixed in n8n 2.21+ or later
- **Pro:** Restores original architecture
- **Con:** Untested, may break other things

**C. Use n8n's built-in Form node**
- n8n has a Form trigger that handles human approval natively
- Supervisor gets a link, opens a form, submits — no Wait node needed
- **Pro:** Native n8n solution, clean UX
- **Con:** Requires restructuring the supervisor approval UI

**Question for collaborators:** Is the two-execution handoff acceptable for the POC, or should we invest in fixing the Wait node properly?

---

## 3. Razorpay Payment Links

**Status:** ✅ Fixed — real payment links via Razorpay test mode  
**Resolution:** Razorpay test API keys obtained (no KYC needed for test mode). `wf_bounce_detection` `Create Payment Link` node replaced with a Code node that calls `POST /v1/payment_links/` directly. Bounce alert SMS now contains a real `rzp.io/...` URL. Verified end-to-end — SMS received on phone with working payment link.

**Key gotchas:**
- n8n's httpBasicAuth credential type does not apply the Authorization header in HTTP Request nodes → used a Code node with `https` module and manual `Buffer.from(key+':'+secret).toString('base64')` instead
- Razorpay requires unique `reference_id` per payment link → appended `Date.now()` timestamp to loan_id
- `require('https')` requires `NODE_FUNCTION_ALLOW_BUILTIN=https` in docker-compose
- `$env.RAZORPAY_KEY_ID` / `$env.RAZORPAY_KEY_SECRET` require those vars explicitly in docker-compose n8n env block

**What was blocked:**  
Razorpay test account was assumed to need PAN/KYC — in fact test mode API keys are available immediately after signup with no KYC required.

---

## 4. Field Agent App Backend

**Status:** `Push to Field Agent App` node exists but silently fails  
**Impact:** Ramesh's app never receives the case brief

**What's there:**  
HTTP Request node `POST http://field-agent-app-backend/api/dispatch` with case details. Currently set to `continueRegularOutput` so it fails silently.

**Payload it sends:**
```json
{
  "loan_id": "LOAN-PK-2024-001",
  "customer_name": "Prem Kumar",
  "emi_amount": 12400,
  "collection_method": "Cash"
}
```

**And the field-collected webhook:**  
`GET /webhook/field-collected?loan_id=LOAN-PK-2024-001` — Ramesh's app calls this when cash is collected. Currently simulated via curl.

**Question for collaborators:**
- Is there an existing field agent app or API we can point to?
- If not, what should the minimal backend look like? (REST endpoint to receive dispatch brief + callback when collected)

---

## 5. Workflow Auto-Chaining vs Manual Triggers

**Status:** Some steps require manual curl triggers  
**Impact:** Demo requires multiple manual steps instead of running end-to-end automatically

**Currently manual (by design — human actions):**
- Supervisor clicks approval link from SMS ✅ correct
- Ramesh marks collected from his app ✅ correct  
- Anjali submits e-mandate ✅ correct

**Currently manual but should be automatic:**
- After OCR confirms → field recommendation should auto-trigger (currently needs Orchestrator hit)
- After tele rehab → NEXT_CYCLE monitoring should auto-trigger (currently needs Orchestrator hit)

**Proposed fix:**  
Add `Trigger Next Step` Execute Workflow node at the end of `wf_ocr_screenshot` and `wf_tele_rehab` to automatically chain to the next workflow. This reduces demo curl commands from ~10 to just the 3 human actions.

**Question for collaborators:** Should we add auto-chaining now, or keep explicit triggers for demo control/debuggability?

---

## 6. AWS Textract vs Rekognition for OCR

**Status:** Rekognition in use  
**Impact:** Different response format, different capabilities

**What happened:**  
AWS Textract `DetectDocumentText` is not available in `ap-south-1`. Replaced with AWS Rekognition `DetectText` which IS available in `ap-south-1`.

**Comparison:**
| | Textract | Rekognition |
|---|---|---|
| Available in ap-south-1 | ❌ No | ✅ Yes |
| Structured data extraction | ✅ Tables, forms | ❌ Text only |
| Bank statement analysis | ✅ Better | ⚠️ Basic |
| Current implementation | Removed | In use |

**Options:**

**A. Keep Rekognition** *(currently implemented)*  
Works for screenshots. Sufficient for account error message OCR.

**B. Route Textract through us-east-1**  
Change Textract endpoint to `us-east-1`. S3 bucket stays in `ap-south-1` (cross-region access works).

**Question for collaborators:** Is Rekognition sufficient for the types of screenshots Prem would send, or do we need Textract's structured extraction capabilities?

---

## 7. ngrok URL Management

**Status:** Using `$vars.WEBHOOK_URL` in n8n (set once in Settings → Variables)  
**Impact:** Every ngrok restart needs the variable updated in n8n UI

**Current setup:**
- `$vars.WEBHOOK_URL` = ngrok URL (set in n8n Settings → Variables)
- All workflow SMS/call URLs reference this variable
- On ngrok restart: update one variable, all workflows pick it up

**Production fix:**  
Deploy n8n on a real domain (EC2, ECS, etc.). Remove ngrok entirely. No variable needed — `WEBHOOK_URL` becomes a stable env var.

**No action needed for POC.** Documented here for awareness.

---

## 8. Sarvam AI Voice Bot Testing

**Status:** Real Sarvam AI key added (`sk_4ubl9w5v_...`), pipeline restored  
**Impact:** Voice bot now uses real STT but hasn't been tested end-to-end with a real call

**What's implemented:**
- `Is Mock Recording?` IF node: if `RecordingUrl === 'mock'` → use transcript from payload (for curl testing)
- Otherwise → Download Recording from Twilio → Sarvam AI Saaras v3 → Extract reason code

**To test the real voice flow:**
1. Case must be `BOUNCED` with `bounce_date = yesterday`
2. Trigger `wf_voice_bot_bounce` manually (or wait for 9 AM schedule)
3. Call placed to customer phone via Twilio
4. Customer speaks → Twilio records → Sarvam AI transcribes
5. Reason code extracted and written to DB

**Question for collaborators:** When should we do a live voice test? Any concerns with the Sarvam AI integration?

---

## Summary Table

| # | Issue | Current State | Effort to Fix | Priority |
|---|---|---|---|---|
| 1 | Bedrock SigV4 | ✅ Fixed — Lambda proxy + API Gateway | — | — |
| 2 | Wait node bug | ✅ Working — two-exec handoff | — | — |
| 3 | Razorpay payment links | ✅ Fixed — real test mode links | — | — |
| 4 | Field agent app | ⏳ Silent fail — no backend | High (backend needed) | High |
| 5 | Auto-chaining | ⏳ 2 manual curl steps remain | Low (add Execute Workflow nodes) | Medium |
| 6 | Textract vs Rekognition | ✅ Fixed — Rekognition in use | — | — |
| 7 | ngrok URL | ✅ Working — $vars.WEBHOOK_URL | — (prod: deploy to real domain) | Low |
| 8 | Voice bot (Sarvam AI) | ⏳ Integrated, untested E2E | Low (live test call) | High |
