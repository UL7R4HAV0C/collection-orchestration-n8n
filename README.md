# Collections Orchestration

When a loan customer's monthly auto-debit (NACH) bounces, somebody has to find out why, collect the money and repair the
mandate so that it does not happen again. This project runs that journey as eleven [n8n](https://n8n.io) workflows, with a
dashboard for the steps that need a person.

![The dashboard: every case on one line, with the ones that need a person on top](docs/dashboard.png)

It is a demo that runs on one computer. The customers, loans and phone numbers in it are made up.

## What happens to a case

```
PRE_DUE > BOUNCED > REASON_DISCOVERED > OCR_CONFIRMED > FIELD_PENDING > FIELD_DISPATCHED
        > COLLECTED > REHAB_ALLOCATED > NACH_REREGISTERED > NEXT_CYCLE > CLOSED
```

1. **Before the due date** the customer gets reminders by SMS and phone.
2. **When the debit bounces** a payment link goes out. If it is not paid, a voice bot calls and asks why. The answer is
   transcribed and turned into a reason code.
3. **The customer sends a screenshot** of the bank's message on WhatsApp. OCR checks it against what they said.
4. **A supervisor approves a field visit.** No agent leaves without that approval.
5. **Once the money is in**, an AI summary tells the tele-caller what to fix, and they agree a new mandate.
6. **The next debit decides.** Cleared closes the case, failed sends it back for another mandate.

A customer can pay online at any point, which stops the calls. Paying twice is flagged for a refund.

## How it is built

```
Browser > dashboard (React) > backend (FastAPI) > n8n workflows > PostgreSQL
                                                       |
             Twilio, Razorpay, Sarvam AI, AWS Rekognition and S3, Claude on Bedrock (through a Lambda)
```

| Folder | What is in it |
|---|---|
| `n8n/workflows` | The eleven workflows. [docs/workflows.md](docs/workflows.md) explains each one |
| `backend` | API for the dashboard: login, cases, actions |
| `frontend` | The dashboard. Its design rules are in [frontend/DESIGN.md](frontend/DESIGN.md) |
| `lambda/case_analysis` | The function that calls Claude on Bedrock |
| `postgres` | Tables for a new database (`init`) and changes for an existing one (`migrations`) |
| `scripts` | Setup, import and activation |
| `tests/e2e` | Tests of the real workflows in a sealed copy with fake providers |
| `docs` | [Business flow](docs/business-flow.md), workflow reference, and a storyboard to open in a browser |

## Run it

[SETUP.md](SETUP.md) has every step. In short:

```bash
cp .env.example .env        # then fill it in
docker compose up -d
bash n8n/import.sh && python scripts/setup_n8n.py && python scripts/activate_workflows.py
docker compose exec backend python manage_users.py add asha --name "Asha Rao" --role admin
```

Then open http://localhost:5173 and sign in.

| Role | Can do |
|---|---|
| `admin` | Everything |
| `supervisor` | Approve or hold visits, confirm cash, record debits, send reminders |
| `tele_caller` | Call customers, submit mandates, record debits, send reminders |
| `viewer` | Look only |

## Test it

```bash
docker compose exec backend python -m pytest -q
docker compose exec frontend npx vitest run
python -m pytest lambda/case_analysis
bash tests/e2e/run.sh
```

The end-to-end suite starts its own n8n and Postgres with fake Twilio, Razorpay, Sarvam and AWS and no route to the internet,
so it can never contact a real person.

## Security

- Every n8n webhook checks its caller: a shared key for the backend, the signature for Twilio, and for Razorpay a look-up of
  the payment itself. An empty key refuses everything.
- The dashboard needs a login. Each action checks the role, and the name in the history comes from the login.
- All SQL uses parameters.
- Customers are only called between 8:00 and 19:00 India time (`CALLING_HOURS`).
- Everything listens on this computer only. ngrok exposes n8n for the provider callbacks, so give the n8n owner account a
  strong password.

Docker runs development servers here. Before real use, put the dashboard behind HTTPS and build it for production.

Found a security problem? Please contact the maintainer before posting the details in a public issue.

## Known limits

- `loan_accounts` and `field_agents` are stand-ins for a loan system and a field app. The agent's distance is not calculated.
- Every bounce follows the same path. Return codes are recorded but do not change the route.
- There is no Do Not Disturb register check and no limit on contacts per week. Real collections need both.
- Twilio's WhatsApp sandbox only reaches people who joined it.
