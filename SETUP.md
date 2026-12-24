# Setup

Short version of how to run this project. Every command is labelled with the shell it runs in.

## What you need

| Item | Why |
|---|---|
| Docker Desktop | n8n, PostgreSQL, backend, dashboard |
| Python 3 (`pip install psycopg2-binary boto3`) | setup scripts (`boto3` only for AWS, `psycopg2` only for the demo seed) |
| ngrok | public URL so Twilio and Razorpay can reach n8n |
| Twilio, Sarvam AI, AWS, Razorpay (test mode) accounts | SMS and calls, speech to text, S3/Rekognition/Bedrock, payment links |

## How it fits together

- The **dashboard** (http://localhost:5173) talks to the **backend**. The backend calls n8n webhooks
  (`POST /webhook/<path>`, JSON, header `x-internal-key`). There is no curl step in the journey.
- **Twilio and Razorpay** call n8n through ngrok. Twilio requests are checked with `TWILIO_AUTH_TOKEN`
  and the `X-Twilio-Signature` header, Razorpay payments are checked by asking Razorpay.
- **Settings** (phone numbers, timings, keys) are environment variables of the n8n container, filled from `.env`.
  n8n Variables are not used (community edition does not have them).
- Every message and call is logged to the `case_events` table; the dashboard activity feed reads it.

## First-time setup

**1. Clone and create `.env`** (Git Bash or WSL)

```bash
git clone <repo-url>
cd collection-orchestration-n8n
cp .env.example .env
```

Fill in `.env`. Leave `N8N_API_KEY` and `WEBHOOK_URL` for steps 3 and 4. Things people miss:

- `N8N_ENCRYPTION_KEY` and `INTERNAL_WEBHOOK_KEY`: generate each with `python3 -c "import secrets; print(secrets.token_hex(24))"`.
  `INTERNAL_WEBHOOK_KEY` ships empty on purpose (an empty key makes every webhook refuse everything); `setup_n8n.py` stops until you set it.
- `TWILIO_PHONE_NUMBER` is the number Twilio gave you (the sender), not your own phone.
- `TWILIO_WHATSAPP_NUMBER` is the WhatsApp sender (sandbox: `+14155238886`), written without `whatsapp:`.
- `SUPERVISOR_PHONE`, `TELE_CALLER_PHONE`, `FIELD_AGENT_PHONE`: staff numbers. If one is empty that message is
  skipped and logged. It is never sent to the customer instead.
- `DASHBOARD_URL`, `PAYMENT_WAIT_SECONDS` (default 60) and `CALL_RETRY_MINUTES` (default 120) have working defaults.
- `CALLING_HOURS` (default `8-19`): customers are only called between these hours, India time.

**2. Start the containers** (Git Bash or WSL)

```bash
docker compose up -d
```

n8n is on http://localhost:5679, PostgreSQL on localhost:5433.
pgAdmin is optional: set `PGADMIN_PASSWORD` in `.env`, then `docker compose --profile tools up -d pgadmin` (http://localhost:5050).
After any change to `docker-compose.yml` or `.env`, run `docker compose up -d` again. `docker compose restart` does not reload them.

A fresh database gets all tables from `postgres/init/`. An **existing** database needs the new tables once:

```bash
docker compose exec -T postgres psql -U n8n -d n8n < postgres/migrations/003_case_events_and_agent_phone.sql
docker compose exec -T postgres psql -U n8n -d n8n < postgres/migrations/004_staff_login.sql
```

**3. n8n account and API key**

Open http://localhost:5679, create the owner account, then Settings > n8n API > Create API key and put it in `.env` as `N8N_API_KEY`.

**4. ngrok** (separate Git Bash window, keep it open)

```bash
ngrok http 5679
```

```bash
python scripts/update_ngrok_url.py https://<your-forwarding-url>
docker compose up -d n8n backend
```

The script writes `WEBHOOK_URL` into `.env`. Run it again whenever ngrok gives you a new URL (free plan: every restart).
It prints two more things to set by hand: the Twilio WhatsApp sandbox inbound URL and the Razorpay webhook URL.

**5. AWS and the case-analysis Lambda** (once; optional if you only use the dashboard with mock AI)

```bash
S3_BUCKET=<your-bucket-name> python scripts/setup_aws.py
python scripts/deploy_lambda.py
```

`deploy_lambda.py` prints `CASE_ANALYSIS_API_URL` and `CASE_ANALYSIS_API_KEY`. Put both in `.env`, then run
`docker compose up -d n8n` so n8n sees the URL. If the AI service is down the workflow still finishes the case as `MANUAL_REVIEW`.

**6. Import, credentials, publish** (Git Bash or WSL, repo root)

```bash
bash n8n/import.sh
python scripts/setup_n8n.py
python scripts/activate_workflows.py
```

- `import.sh` creates or updates every workflow by name, fixes the sub-workflow ids and imports again if any changed.
- `setup_n8n.py` creates all credentials the workflows use from `.env` and wires them in. It lists any credential
  it could not create; create that one in the n8n UI (Settings > Credentials) with exactly the same name and run it again.
- `activate_workflows.py` publishes in dependency order. In n8n 2.x "Publish" is "Activate". It exits 1 and says how many workflows are not active when one is missing or fails.

**7. Dashboard login**

```bash
docker compose exec backend python manage_users.py add <username> --name "<Full Name>" --role admin
```

It asks for a password (12 characters or more). Other roles: `supervisor`, `tele_caller`, `viewer`. The same script has
`list`, `password`, `disable` and `enable`. A login lasts 12 hours.

Working alone on your own computer? Set `DASHBOARD_LOGIN=off` in `.env`, run `docker compose up -d` and skip this step. It is
ignored as soon as the dashboard is open to the network.

The dashboard listens on this computer only. To open approval links from a phone, set `DASHBOARD_BIND=0.0.0.0` and `DASHBOARD_URL`
in `.env` and run `docker compose up -d`. Do that only on a network you trust.

**8. Demo data** (optional)

```bash
set -a; . ./.env; set +a
python scripts/seed_demo_cases.py
```

Adds 8 cases across the pipeline, each with its own dummy phone number (`+9100000000xx`). Running it again skips loans that
already have a case. `--reset` removes the seeded loans first. To make a case reach a real phone, change that number in the database.

## Returning session

```bash
docker compose up -d
ngrok http 5679
python scripts/update_ngrok_url.py https://<new-url>
docker compose up -d n8n backend
```

Only if you edited a workflow file: `bash n8n/import.sh`, `python scripts/setup_n8n.py`, `python scripts/activate_workflows.py`.

## When things go wrong

| Problem | Fix |
|---|---|
| "references workflow X which is not published" | `bash n8n/import.sh` (it fixes ids), then `python scripts/activate_workflows.py` |
| Duplicate workflows | `python scripts/delete_all_workflows.py`, then step 6 |
| A webhook answers 401 | `x-internal-key` header missing or different from `INTERNAL_WEBHOOK_KEY` in the n8n container. After changing `.env`: `docker compose up -d n8n backend` |
| Twilio callback answers 401/403 | `WEBHOOK_URL` does not match the URL Twilio called (check ngrok), or `TWILIO_AUTH_TOKEN` is wrong |
| New variable in `.env` not seen by n8n | Add it to the `n8n` environment block in `docker-compose.yml` (n8n only sees what is listed there) and run `docker compose up -d n8n` |
| Python fails with cp1252 errors on Windows | Run the scripts from Git Bash or WSL, or set `PYTHONUTF8=1` |
| Port 5679 or 5433 is taken | Change the port in `docker-compose.yml`, then `docker compose down && docker compose up -d` |
| ngrok TLS error on a company network | In `ngrok.yml` under `agent:` add `root_cas: host`, or use a phone hotspot |
| Lambda errors | `python scripts/check_lambda_logs.py` |

Check one case:

```bash
docker compose exec postgres psql -U n8n -d n8n -c "SELECT loan_id, case_status, ai_resolution_path, case_closed_at FROM case_state ORDER BY created_at DESC LIMIT 10;"
docker compose exec postgres psql -U n8n -d n8n -c "SELECT created_at, kind, ok, detail FROM case_events ORDER BY id DESC LIMIT 20;"
```

## Scripts

| Script | What it does |
|---|---|
| `bash n8n/import.sh` | Imports all workflows by name, fixes sub-workflow ids |
| `python scripts/setup_n8n.py` | Creates every credential the workflows use, wires them in |
| `python scripts/fix_workflow_ids.py` | Points every Execute Workflow node at the current id (import.sh runs it) |
| `python scripts/activate_workflows.py` | Publishes workflows, callees first |
| `python scripts/update_ngrok_url.py <url>` | Sets `WEBHOOK_URL` in `.env`, names the containers to recreate |
| `python scripts/seed_demo_cases.py` | Demo cases, one dummy phone each, no duplicates (needs `POSTGRES_PASSWORD` in the environment) |
| `python scripts/setup_aws.py` | S3 bucket, Bedrock access check |
| `python scripts/deploy_lambda.py` | IAM role, Lambda, API Gateway, prompts (run once) |
| `python scripts/check_lambda_logs.py` | Recent Lambda logs |
| `python scripts/delete_all_workflows.py` | Deletes every workflow in n8n (asks first) |
| `python -m pytest lambda/case_analysis` | Lambda unit tests (no AWS calls) |

## What is real and what is stubbed

| Part | Status |
|---|---|
| PostgreSQL state machine, `case_events` log | Real |
| Twilio SMS, WhatsApp, voice | Real (trial accounts only reach verified numbers; WhatsApp sandbox users must opt in first) |
| Razorpay payment links | Real, test mode (`rzp_test_*`) |
| Sarvam speech to text, S3, Rekognition | Real |
| Bedrock Claude | Real, through the Lambda proxy |
| `loan_accounts`, `field_agents` | Stub tables (replace with CRM and field app) |
| Field agent app | Stub: the agent is told by message, there is no app |

## Ports

| Service | URL |
|---|---|
| n8n | http://localhost:5679 |
| Dashboard | http://localhost:5173 |
| PostgreSQL | localhost:5433 |
| pgAdmin (optional) | http://localhost:5050 (`admin@collections.local`, password from `PGADMIN_PASSWORD`) |
| ngrok inspector | http://localhost:4040 |
