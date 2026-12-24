# Collections Orchestration

An event-driven system that takes a loan customer from a bounced auto-debit to a working mandate, built on n8n.

When a monthly auto-debit (NACH) bounces, somebody has to find out why, collect the money and repair the mandate so that it does not bounce again. That work is usually spread over call lists, chats and spreadsheets, and cases get lost between teams. Here eleven workflows move every case forward, a voice bot and OCR find the reason, and a dashboard stops at the few steps where a person must decide.

```
bounce -> payment link -> voice call -> bank screenshot -> approved field visit -> cash -> new mandate -> next debit clears
```

![Collections Orchestration demo](docs/demo/collections-demo.gif)

*23-second demo. [Download the full-quality mp4](https://github.com/UL7R4HAV0C/collection-orchestration-n8n/raw/main/docs/demo/collections-demo.mp4) (with music). Music: "Happy Beats / Business Moves vol. 10" by Sascha Ende, [ende.app](https://ende.app), licensed CC BY 4.0.*

The project is a demo that runs on one computer. The customers, loans and phone numbers in it are made up.

---

## What it does

1. **Reminds** the customer before the due date: SMS 10 days and 1 day ahead, a phone call 5 days ahead.
2. **Reacts to the bounce** with a payment link by SMS, then waits. If the customer pays, the calls stop.
3. **Calls and asks why.** A voice bot records the answer, Sarvam AI transcribes it and Claude turns it into a reason code. No answer means another try, three at most, and only between 8:00 and 19:00 India time.
4. **Checks the evidence.** The customer sends a screenshot of the bank's message on WhatsApp. Rekognition reads it, Claude classifies it, and a blurry one is asked for again.
5. **Asks a supervisor.** A field agent is suggested, and nobody is sent until a supervisor approves the visit.
6. **Collects** in cash or through a payment link. A double payment is flagged for a refund.
7. **Repairs the mandate.** Claude writes a brief of the whole case, and a tele-caller agrees a new account with the customer.
8. **Watches the next debit.** Cleared closes the case. Failed sends it back for another mandate.

Every step is written to the case history, including the messages that could not be sent.

---

## Repository layout

```
n8n/workflows/          the eleven workflows as JSON, plus import.sh one level up
backend/                FastAPI service for the dashboard: login, roles, cases, actions
  routers/              cases, actions, activity, executions, session
  tests/                pytest suite, SQL tests run on temporary tables
frontend/               React 19 + TypeScript + Vite dashboard
  src/domain/           case rules: stages, next step, roles, formats
  DESIGN.md             the "railway line" design system
lambda/case_analysis/   function that calls Claude on Bedrock, with its prompts and IAM policy
postgres/
  init/                 tables and demo data for a new database
  migrations/           changes for an existing one
scripts/                AWS setup, Lambda deploy, credentials, activation, demo cases
tests/e2e/              the real workflows in a sealed copy, with fake providers
docs/                   business flow, workflow reference, storyboard
```

---

## Architecture

```
browser
   |
   v
dashboard :5173       React, passes /api on to the backend
   v
backend :8000         FastAPI: login, roles, reads cases, starts actions
   |-- postgres :5433      case_state, case_events, staff accounts, n8n's own data
   '-- n8n :5679           eleven workflows, called with a shared key
          |-- Twilio            SMS, voice calls, WhatsApp
          |-- Razorpay          payment links and payment confirmation
          |-- Sarvam AI         speech to text for Indian languages
          |-- AWS               S3 for recordings and screenshots, Rekognition for OCR
          '-- API Gateway -> Lambda -> Claude on Bedrock
```

All ports are bound to `127.0.0.1`. The providers reach n8n's webhooks through an ngrok tunnel.

### Who decides what

| Role | Job | Constraint |
|---|---|---|
| **Workflows** | Reminders, calls, evidence, messages, state changes | Each step only works from the right case status, so a repeated request changes nothing |
| **Claude** | Reason codes, screenshot labels, the case brief | Suggests only. If it fails, the case goes to staff |
| **Supervisor** | Approves or holds a field visit | No visit without it |
| **Tele-caller** | Agrees the new mandate with the customer | Cannot approve visits |

---

## The workflows

| Workflow | Started by | What it does |
|---|---|---|
| `00_orchestrator` | a bounce, or Razorpay | Runs the payment window, and settles online payments after checking them with Razorpay |
| `01_wf_pre_due_sms` | daily | SMS reminders 10 days and 1 day before the due date |
| `02_wf_pre_due_voice` | daily | Reminder call 5 days before |
| `03_wf_bounce_detection` | bounce webhook | Marks the case, sends the payment link |
| `04_wf_voice_bot_bounce` | orchestrator, daily | Calls, records, transcribes, finds the reason, retries |
| `05_wf_ocr_screenshot` | WhatsApp message | Reads and labels the bank screenshot, asks again if it is blurry |
| `06_wf_field_recommend` | saved evidence, or three missed calls | Suggests an agent and waits for the supervisor |
| `07_wf_field_collection` | approval | Informs agent and customer, records the cash, sends a receipt |
| `08_wf_case_analysis` | collected cash | Asks Claude for the brief and the way to repair the mandate |
| `09_wf_tele_rehab` | the brief | Informs the tele-caller, stores the new mandate |
| `10_wf_next_cycle_monitor` | new mandate, daily | Reminds before the next debit, then closes or reopens the case |

[docs/workflows.md](docs/workflows.md) covers the inputs, checks and database writes of each one. [docs/business-flow.md](docs/business-flow.md) explains the business side.

### Case states

```
PRE_DUE -> BOUNCED -> REASON_DISCOVERED -> OCR_CONFIRMED -> FIELD_PENDING -> FIELD_DISPATCHED
        -> COLLECTED -> REHAB_ALLOCATED -> NACH_REREGISTERED -> NEXT_CYCLE -> CLOSED
```

---

## The dashboard

Every case is a train on one line. Yellow is used for one thing only: a person has to act here.

![A tour of the dashboard](docs/demo/dashboard-tour.gif)

| Page | What it shows |
|---|---|
| Cases | The line with all open cases, the ones that need a person on top, then a searchable list |
| Case | Where it stands, why the payment failed, the evidence, the full history |
| Approvals | Field visits waiting for a supervisor |
| Activity | The latest events over all cases |
| Automation | Recent workflow runs and the step where one failed |

| Role | Can do |
|---|---|
| `admin` | Everything |
| `supervisor` | Approve or hold visits, confirm cash, record debits, send reminders |
| `tele_caller` | Call customers, submit mandates, record debits, send reminders |
| `viewer` | Look only |

---

## Quick start

You need Docker, Python 3 and accounts with Twilio, Razorpay, Sarvam AI and AWS. [SETUP.md](SETUP.md) has every step. In short:

```bash
cp .env.example .env        # then fill it in
docker compose up -d
bash n8n/import.sh && python scripts/setup_n8n.py && python scripts/activate_workflows.py
docker compose exec backend python manage_users.py add asha --name "Asha Rao" --role admin
```

Open http://localhost:5173 and sign in. Working alone on your own computer? Set `DASHBOARD_LOGIN=off` in `.env` and skip the last command.

---

## Tests

```bash
docker compose exec backend python -m pytest -q
docker compose exec frontend npx vitest run
python -m pytest lambda/case_analysis
bash tests/e2e/run.sh
```

The end-to-end suite starts its own n8n and Postgres with fake Twilio, Razorpay, Sarvam and AWS and no route to the internet, so it can never contact a real person. It runs the real workflow files through the happy path, payment during the wait, unanswered calls, AI failures, failed debits, replayed payments and forged requests.

GitHub Actions runs all four suites on every push to `main` and scans the whole history for keys.

---

## Security

- **Webhooks check their caller:** a shared key for the backend, the signature for Twilio, and for Razorpay a look-up of the payment itself. An empty key refuses everything.
- **Roles are checked on the server** for each action, and the name in the history comes from the login. The login can only be switched off while the dashboard is closed to the network.
- **All SQL uses parameters.**
- **ngrok exposes n8n** for the provider callbacks, so give the n8n owner account a strong password.

Docker runs development servers here. Before real use, build the dashboard for production and put it behind HTTPS.

Found a security problem? Please contact the maintainer before posting the details in a public issue.

---

## Known limits

- `loan_accounts` and `field_agents` are stand-ins for a loan system and a field app. The agent's distance is not calculated.
- Every bounce follows the same path. Return codes are recorded but do not change the route.
- There is no Do Not Disturb register check and no limit on contacts per week. Real collections need both.
- Twilio's WhatsApp sandbox only reaches people who joined it.

---

## License

Released under the [MIT License](LICENSE). The music in the demo video is not covered by it: it is licensed CC BY 4.0, as credited above.
