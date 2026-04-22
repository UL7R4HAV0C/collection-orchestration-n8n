# Prerequisite — Prem Kumar Collections Flow

This document is a detailed reference for `prem-kumar-seized-account.html`. It describes the end-to-end agentic collections workflow that we will later implement in n8n.

Read this before touching the n8n build. Every node we design should trace back to a step, an agent, or a pattern described here.

---

## 1. Business Context

A lender runs an automated collections system for personal loans. When a customer's auto-debit (NACH) fails, the system must:

1. Detect the failure in real time
2. Find out *why* it failed (without assuming)
3. Recover the current EMI payment
4. Fix the root cause so future EMIs go through
5. Verify the fix worked on the next cycle

The HTML file tells this story through one specific customer: **Prem Kumar**, whose bank account got seized, causing his NACH debit to bounce.

### Loan facts
- **Customer:** Prem Kumar
- **Product:** Personal Loan
- **EMI amount:** ₹12,400
- **Due date:** 15th of every month
- **Root cause of bounce:** HDFC account under legal hold (seized)
- **Full resolution cycle:** 18 days from first bounce to closed case

---

## 2. The Agents (8 total)

Each agent is a specialised worker. None of them is a "super-agent" that does everything — they coordinate through a central **Orchestrator**.

| # | Agent | Responsibility | Typical Tools/APIs |
|---|-------|----------------|--------------------|
| 1 | **Collections Orchestrator** | Central router. Decides which agent runs next based on events and state. | Internal event bus, state store |
| 2 | **Engagement Agent** | Sends all outbound messages (SMS, WhatsApp). Owns message templates and timing. | Twilio / MSG91 / Gupshup / WhatsApp Business API |
| 3 | **Voice Bot Agent** | Makes conversational outbound calls. No IVR keypad menus — natural conversation. Captures structured reason codes from free-form speech. | Retell AI / Exotel / Plivo + LLM (STT + TTS + reasoning) |
| 4 | **Sentinel Agent** | Real-time monitor of NACH debit events. Emits bounce/success events. | NACH return file parser, webhook from bank/processor |
| 5 | **Risk Intelligence Agent** | Maintains customer risk score and delinquency flags. Elevates priority on bounce, clears flags on success. | Internal risk service / DB |
| 6 | **Vision Agent** | OCR on customer-shared screenshots. Extracts error text, bank name, failure reason, returns a confidence score. | Google Vision / Claude vision / Tesseract |
| 7 | **Field Operations Agent** | Geo-matches customer address to nearest available field agent. Builds dispatch briefs. Tracks on-ground outcomes. | CRM, distance matrix API, field-agent mobile app backend |
| 8 | **Payment Agent** | Generates alternate payment links (UPI, net banking) with expiry. | Payment gateway (Razorpay / Cashfree / PayU) |
| 9 | **AI Case Analysis Agent** | Reads the full case thread after immediate recovery. Decides the root-cause fix (e.g. re-register NACH on a new account). Allocates to the right team with a structured brief. | LLM (Claude/GPT) + case history DB |
| 10 | **Tele Support Agent** | Assists human tele-callers in real time during the NACH re-registration call. Surfaces forms, logs consent, confirms verification steps. | LLM + e-mandate registration APIs |

*(The HTML lists "8 agents" in the footer but 10 distinct names appear across the steps — some are sub-roles of the Orchestrator. For the n8n build, treat each named agent as a separate workflow or sub-workflow.)*

---

## 3. The 4 Patterns

These are the agentic design patterns the demo is showcasing. Every n8n workflow we build should be tagged with which of these it implements.

### 3.1 Multi-agent coordination
Multiple agents contribute to a single outcome, coordinated through the Orchestrator. Example: on bounce, Sentinel detects → Risk elevates priority → Engagement sends SMS → Voice Bot schedules call. No single agent "owns" the full outcome.

### 3.2 Human-in-the-loop
The system pauses and waits for a human decision at critical points — it does not auto-dispatch field agents or auto-decide rehab paths. Examples: supervisor approves field visit; tele-caller handles NACH re-registration.

### 3.3 Tool use & APIs
Agents call concrete external services to *do* things in the real world — send SMS, place calls, run OCR, fetch geo data, submit e-mandates, generate payment links.

### 3.4 Parallel execution
On a trigger event, multiple agents fire simultaneously rather than sequentially — e.g. the bounce event triggers Risk + Engagement + Sentinel logging all in parallel.

---

## 4. The 5 Phases

The 13 steps group into 5 phases. Each phase has a distinct purpose and a distinct set of active agents.

```
Phase 1: Pre-Due           (steps 1-3)  — routine reminders
Phase 2: Bounce Response   (steps 4-6)  — discover what went wrong
Phase 3: Field Resolution  (steps 7-8)  — recover the payment
Phase 4: NACH Rehab        (steps 9-10) — fix the root cause
Phase 5: Next Cycle        (steps 11-13)— verify the fix
```

---

## 5. Step-by-Step Detail (all 13 stages)

Each step is documented with: **timing · phase · active agents · patterns · what happens · concrete event**.

### Step 1 — Pre-due SMS (first nudge)
- **Timing:** T−10 days
- **Phase:** Pre-Due
- **Agents:** Engagement Agent
- **Patterns:** Tool use & APIs
- **What happens:** Engagement Agent scans the EMI calendar and triggers an automated SMS. Routine reminder — system has no knowledge of any issue yet.
- **Event:**
  > SMS to Prem: *"Dear Prem, your EMI of ₹12,400 is due on 15-Jan. Please ensure sufficient balance in your linked account. — [Lender]"*

### Step 2 — Pre-due voice bot confirmation call
- **Timing:** T−5 days
- **Phase:** Pre-Due
- **Agents:** Voice Bot Agent, Collections Orchestrator
- **Patterns:** Tool use & APIs
- **What happens:** Voice Bot places a conversational outbound call. Natural dialogue (no keypad prompts). Asks Prem to verbally confirm awareness. Logs outcome.
- **Event:**
  > Voice Bot: *"Hi Prem, I'm calling from [Lender] about your upcoming EMI of ₹12,400 due on 15-Jan. Can you confirm you're all set?"*
  > Prem: *"Yes, I'm aware. Should be fine."*
  > Log: Connected. Verbal confirmation received.

### Step 3 — Pre-due SMS (final reminder)
- **Timing:** T−1 day
- **Phase:** Pre-Due
- **Agents:** Engagement Agent
- **Patterns:** Tool use & APIs
- **What happens:** Final day-before SMS. Standard reminder with amount. No alternate payment link — no issue known.
- **Event:**
  > SMS: *"Reminder: Your EMI of ₹12,400 will be auto-debited tomorrow (15-Jan). Please ensure your account has sufficient balance."*

### Step 4 — NACH bounces
- **Timing:** T (due date, 6:00 AM)
- **Phase:** Bounce Response
- **Agents:** Sentinel, Risk Intelligence, Collections Orchestrator, Engagement (all in parallel)
- **Patterns:** Multi-agent coordination · Parallel execution · Tool use & APIs
- **What happens:** NACH debit fires at 6 AM. Bank returns `RTRN-005` (technical failure). Reason unknown to the system. Sentinel emits bounce event. In parallel: Risk raises priority to High, Engagement sends a bounce alert SMS with a payment link.
- **Event:**
  > NACH return: **RTRN-005 — Technical failure** (reason unknown)
  > Risk score: Priority → **High**
  > SMS: *"Your EMI of ₹12,400 could not be processed today. Please pay immediately: [link]"*
  > Parallel agents fired: Risk ✓ | Engagement ✓

### Step 5 — Voice bot discovers account is seized
- **Timing:** T+1 day
- **Phase:** Bounce Response
- **Agents:** Voice Bot, Payment Agent, Risk Intelligence
- **Patterns:** Multi-agent coordination · Tool use & APIs
- **What happens:** Voice Bot calls next morning. Opens conversationally — does *not* accuse or assume. Asks Prem what happened. Prem reveals, in his own words, that his account has been seized. Voice Bot captures this as a structured reason code and triggers Payment Agent to send an alternate payment link immediately.
- **Event:**
  > Voice Bot: *"We noticed your EMI could not be processed yesterday. Could you help us understand what happened?"*
  > Prem: *"My bank account has been seized. I can't make any transactions from it."*
  > Voice Bot: *"I'm sorry to hear that. Let me send you a payment link so you can pay from another method."*
  > Reason code logged: `CUSTOMER_STATED_ACCT_SEIZED`
  > Payment link sent: UPI / net banking, 24-hr expiry

### Step 6 — Screenshot + OCR confirmation
- **Timing:** T+1 day (same call)
- **Phase:** Bounce Response
- **Agents:** Voice Bot, Vision Agent, Engagement Agent
- **Patterns:** Multi-agent coordination · Tool use & APIs
- **What happens:** Prem tries the payment link, hits an error on the bank portal. Voice Bot (still on the call) asks him to screenshot and send it on WhatsApp. Vision Agent OCRs the image — extracts error text, bank name, failure reason, confidence score. This converts a verbal claim into verifiable evidence, which is required to justify the next step (field visit).
- **Event:**
  > OCR output: *"Transaction failed. Account under legal hold."*
  > Bank: HDFC | Classification: Account blocked | Confidence: 96%
  > Voice Bot: *"I can see from the screenshot that your account has a hold on it. This confirms what you mentioned. Let me escalate this for you."*

### Step 7 — Field dispatch recommendation (held for supervisor)
- **Timing:** T+1 day
- **Phase:** Field Resolution
- **Agents:** Voice Bot, Field Operations, Collections Orchestrator
- **Patterns:** Multi-agent coordination · Tool use & APIs · **Human-in-the-loop**
- **What happens:** Voice Bot raises a field-assignment recommendation. Field Ops Agent geo-matches Prem's CRM address against available field agents — Ramesh is 2.3 km away, earliest slot tomorrow 10 AM. **Case waits in supervisor queue — no dispatch until human approval.**
- **Event:**
  > Nearest agent: Ramesh — 2.3 km | Slot: Tomorrow 10:00 AM
  > Recommendation card queued for supervisor
  > Collection method: Cash | Amount: ₹12,400
  > ⏳ **Awaiting supervisor approval.**

### Step 8 — Supervisor approves, cash collected
- **Timing:** T+2 days
- **Phase:** Field Resolution
- **Agents:** Field Operations, Engagement Agent
- **Patterns:** Human-in-the-loop · Tool use & APIs
- **What happens:** Supervisor Vikram reviews the card (call summary, OCR output, reason code) and approves with one action. Field Ops pushes case brief to Ramesh's mobile app. Ramesh visits, collects ₹12,400 cash, marks collected. Prem gets instant WhatsApp receipt.
- **Event:**
  > ✓ Supervisor Vikram approved — 09:14 AM
  > Ramesh dispatched → COLLECTED 10:43 AM
  > WhatsApp: *"Payment of ₹12,400 received by Ramesh. Receipt: #FLD-20847."*

### Step 9 — AI case analysis decides rehab path
- **Timing:** T+3 days
- **Phase:** NACH Rehab
- **Agents:** AI Case Analysis, Collections Orchestrator
- **Patterns:** Multi-agent coordination · Tool use & APIs
- **What happens:** Immediate payment is recovered but the root cause (bounce-prone NACH mandate) is still there. AI Case Analysis reads the full case thread — return code, customer statement, OCR evidence, field outcome, repayment history — and concludes: re-register NACH on a different active account. Auto-allocates to tele team with structured brief.
- **Event:**
  > Resolution path: **Re-register NACH on alternate active account**
  > Tele allocation: Priority Medium | SLA: 48 hrs
  > Brief: *"Assist Prem in registering a new account for NACH mandate."*

### Step 10 — Tele-caller + agent register new e-mandate
- **Timing:** T+4 days
- **Phase:** NACH Rehab
- **Agents:** Tele Support, Engagement Agent
- **Patterns:** Human-in-the-loop · Tool use & APIs
- **What happens:** Tele-caller Anjali receives pre-filled brief. Calls Prem, identifies alternate active account (ICICI), guides him through e-mandate registration. Tele Support Agent surfaces the right form, confirms verification, logs consent. Mandate submitted to bank.
- **Event:**
  > New mandate: ICICI ****4721 | E-mandate (net banking)
  > Status: Submitted to bank | Approval expected: 3 days

### Step 11 — Pre-due confirmation call (next cycle)
- **Timing:** Next billing cycle, ahead of due date
- **Phase:** Next Cycle
- **Agents:** Voice Bot, Collections Orchestrator
- **Patterns:** Tool use & APIs
- **What happens:** Voice Bot calls proactively. Acknowledges previous difficulty without dwelling on it. Confirms new account is registered. Asks Prem directly whether he'll have sufficient balance. Logs the commitment.
- **Event:**
  > Prem: *"Yes, my salary comes in by the 12th. No issues this time."*
  > Commitment logged: `BALANCE_CONFIRMED` — 15-Feb
  > WhatsApp reminder scheduled: 14-Feb

### Step 12 — WhatsApp reminder (day before due)
- **Timing:** T−1 day (next cycle)
- **Phase:** Next Cycle
- **Agents:** Engagement Agent, Payment Agent
- **Patterns:** Tool use & APIs
- **What happens:** WhatsApp reminder references the new ICICI account. Tone acknowledges past difficulty without dwelling. Fallback UPI link included in case Prem prefers manual payment.
- **Event:**
  > WhatsApp: *"Your EMI of ₹12,400 will be auto-debited tomorrow from your ICICI account. Need to pay manually? [UPI link]"*

### Step 13 — NACH succeeds, case closed
- **Timing:** T (due date, next cycle)
- **Phase:** Next Cycle
- **Agents:** Sentinel, Risk Intelligence
- **Patterns:** Tool use & APIs · Parallel execution
- **What happens:** Sentinel monitors NACH deduction in real time. Debit succeeds from new ICICI account. Risk clears delinquency flag, profile returns to Normal. Case auto-closed.
- **Event:**
  > NACH: ₹12,400 — **SUCCESS ✓** | ICICI ****4721 | 06:03 AM
  > Risk: Normal | Delinquency flag: Cleared
  > **Case closed.** Full cycle: 18 days from first bounce.

---

## 6. Key Design Principles (embedded in the flow)

These are the non-obvious decisions baked into the demo. Keep them in mind when designing n8n workflows — they are not accidents.

1. **Never assume the bounce reason.** The system treats `RTRN-005` as "reason unknown" and learns the real cause only by asking Prem. The flow is designed around *discovery*, not pre-assumption.

2. **Verbal → structured → verified.** Customer's verbal claim (step 5) is captured as a reason code, then confirmed via OCR evidence (step 6) before any costly action (field dispatch).

3. **Cheap before expensive.** SMS → voice bot → payment link → field agent. The flow only escalates to costly channels (human field visit) when cheaper paths are exhausted *and* evidence justifies it.

4. **Human-in-the-loop at irreversible decisions.** AI never auto-dispatches field agents or auto-decides rehab paths. Supervisor approves dispatch; human tele-caller handles NACH re-registration.

5. **Immediate recovery ≠ case closed.** Getting the ₹12,400 is not the end. The flow treats root-cause fix (re-registering NACH) as a separate phase, because the customer will bounce again next month otherwise.

6. **Verify the fix.** Phase 5 exists solely to confirm that the rehab worked. Without it, the system doesn't know whether its intervention succeeded.

7. **Parallelism on trigger events.** When NACH bounces, the system does not process sequentially — it fans out to Risk + Engagement + logging simultaneously. Minimises latency.

8. **Tone shifts with context.** Pre-due is neutral. Post-bounce is empathetic ("I'm sorry to hear that"). Next cycle acknowledges past difficulty without dwelling. The Engagement and Voice Bot agents use different templates per phase.

---

## 7. Data & State Touchpoints

For the n8n build, these are the external systems/data the flow reads from or writes to.

| System | Read | Write |
|--------|------|-------|
| **EMI calendar / loan DB** | Due date, amount, customer details | — |
| **CRM** | Registered address, phone, WhatsApp number | Reason codes, case state |
| **NACH processor / bank** | Return codes, debit success events | New mandate submissions |
| **SMS / WhatsApp provider** | Delivery receipts | Outbound messages |
| **Voice provider** | Call outcomes, transcripts | Outbound calls |
| **OCR / Vision service** | Extracted text, confidence | — |
| **Payment gateway** | Link status, payment events | Payment links |
| **Field agent app** | Agent availability, GPS, case outcome | Dispatch, cash collection record |
| **Risk service** | Current score | Priority updates, delinquency flags |
| **Supervisor dashboard** | — | Recommendation cards |
| **LLM (Claude / GPT)** | Case history | Reason codes, case summaries, resolution paths |

---

## 8. What This Is *Not*

- **Not a finished product.** The HTML is a storyboard / demo. No backend code is attached.
- **Not the only customer scenario.** Prem's case (account seizure) is one of many possible bounce reasons. Real production flows would branch on reason code.
- **Not a replacement for legal/regulatory collections rules.** The demo shows the happy path and one failure path. Real systems must handle DND, cooling-off periods, RBI fair-practice rules, etc.

---

## 9. Reference: Open the HTML

```
prem-kumar-seized-account.html
```

Navigate with ← / → arrow keys or click the timeline dots. Each step card shows: active agents, patterns, and the concrete event that occurred.

---

*Use this document as the ground truth when building the n8n workflows. If the HTML and this document ever disagree, re-read the HTML source — it is the original spec.*
