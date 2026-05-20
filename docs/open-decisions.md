# Open Decisions & Issues — Collections Orchestration POC
**Last updated:** 2026-05-14  
**Branch:** `feature/pp`  
**For:** Review and input from all collaborators before implementation

Each item below is either a technical decision that needs a second opinion, a known limitation with multiple fix options, or a design question that affects the demo.

---

## 1. AWS Bedrock SigV4 Signing Bug

**Status:** ✅ Fixed — Lambda proxy via API Gateway (Option C)  
**Impact:** AI case analysis returns fake data instead of real Claude output

**What happened:**  
n8n's HTTP Request node with AWS credentials derives the SigV4 service name from the URL hostname `bedrock-runtime.ap-south-1.amazonaws.com` → signs as `bedrock-runtime`. But AWS InvokeModel expects the signature service to be `bedrock` (the hostname has `-runtime`, the signing service does not). Error: `"Credential should be scoped to correct service: 'bedrock'"`.

**Options:**

**A. Code node with manual SigV4 signing** *(currently favoured)*
- Store `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` as n8n Global Variables (encrypted)
- Code node uses `crypto` (Node.js built-in) to sign the request manually with `service='bedrock'`
- Uses `$vars.AWS_ACCESS_KEY_ID`, `$vars.AWS_SECRET_ACCESS_KEY` inside the Code node
- **Pro:** No infrastructure change, credentials in n8n's encrypted store
- **Con:** ~50 lines of SigV4 implementation in the Code node, harder to maintain

**B. n8n LangChain Bedrock node (`LmChatAwsBedrock`)**
- n8n 2.20.6 ships with a LangChain Bedrock node that handles signing correctly
- Would need to restructure wf_case_analysis to use LangChain chain pattern
- **Pro:** Proper native integration
- **Con:** Larger refactor, LangChain chain pattern adds complexity

**C. AWS Lambda proxy**
- Create a Lambda function that receives the prompt and calls Bedrock
- n8n calls Lambda via HTTP (no SigV4 needed for Lambda if IAM is set up right)
- **Pro:** Clean separation, no n8n signing issues
- **Con:** Extra AWS infrastructure to maintain

**D. Upgrade n8n**
- Check if newer n8n versions fixed the `bedrock-runtime` service name derivation
- **Pro:** Clean fix, no workarounds
- **Con:** May break other things, untested

**Question for collaborators:** Which approach fits best with the production architecture? Does your AWS setup already have a Lambda we can route through?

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

**Status:** Mocked — returns `https://pay.example.com/mock-link`  
**Impact:** Payment link in SMS is a fake URL, cannot actually collect payment

**What happened:**  
Razorpay test account requires PAN for KYC even in test mode. Skipped for now.

**Options:**

**A. Get a Razorpay test account with KYC**
- Takes time but gives real test payment links
- Test mode — no real money involved

**B. Use a UPI deep link instead**
- Generate a UPI intent link (`upi://pay?pa=...`) — no third-party needed
- Simulates real payment behaviour in demo
- **Con:** UPI links only work on mobile, not browser

**C. Keep mock for POC demo**
- Payment orchestration is demonstrated, actual payment is out of scope for POC
- **Pro:** No action needed
- **Con:** Demo audience sees a fake URL

**Question for collaborators:** Is payment link generation in scope for the POC demo, or acceptable to leave mocked?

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
| 1 | Bedrock SigV4 | ✅ Fixed (Lambda + API Gateway) | — | — |
| 2 | Wait node bug | Two-exec handoff | Low-High (keep or upgrade n8n) | Medium |
| 3 | Razorpay | Mocked | Low (KYC needed) | Low |
| 4 | Field agent app | Silent fail | High (backend needed) | High |
| 5 | Auto-chaining | Manual curls | Low | Medium |
| 6 | Textract vs Rekognition | Rekognition | Low (endpoint change) | Low |
| 7 | ngrok URL | $vars solution | None (prod: deploy) | Low |
| 8 | Voice bot test | Untested real flow | Low (live call) | High |
