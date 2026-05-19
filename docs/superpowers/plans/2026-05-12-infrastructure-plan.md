# Collections Orchestration — Infrastructure Implementation Plan (Plan 1 of 2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up a local n8n instance on Docker with PostgreSQL, the `case_state` schema, stub tables, seed data for Prem Kumar, and verified connectivity — ready for workflow building in Plan 2.

**Architecture:** Docker Compose runs n8n + PostgreSQL + pgAdmin. PostgreSQL stores n8n's own tables AND the application schema (case_state, loan_accounts, field_agents). All schema is applied via SQL migration files committed to the repo. n8n credentials are configured manually in the UI after startup.

**Tech Stack:** Docker, docker-compose, PostgreSQL 16, n8n (latest), pgAdmin 4, ngrok (local demo)

---

## File Structure

```
collection-orchestration-n8n/
├── docker-compose.yml              CREATE — all three services
├── .env.example                    CREATE — all required env vars (no secrets)
├── .env                            CREATE locally, never commit
├── .gitignore                      MODIFY — add .env
├── postgres/
│   ├── init/
│   │   ├── 01_case_state.sql       CREATE — case_state table + indexes
│   │   ├── 02_stub_tables.sql      CREATE — loan_accounts + field_agents (STUB)
│   │   └── 03_seed.sql             CREATE — Prem Kumar + Ramesh seed rows
│   └── migrations/                 CREATE dir — future schema changes go here
└── docs/
    └── superpowers/
        └── plans/
            └── 2026-05-12-infrastructure-plan.md   (this file)
```

---

## Task 1: Create docker-compose.yml

**Files:**
- Create: `docker-compose.yml`

- [ ] **Step 1: Write docker-compose.yml**

```yaml
version: '3.8'

services:
  postgres:
    image: postgres:16
    restart: always
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: n8n
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./postgres/init:/docker-entrypoint-initdb.d
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d n8n"]
      interval: 5s
      timeout: 5s
      retries: 5

  n8n:
    image: n8nio/n8n:latest
    restart: always
    ports:
      - "5678:5678"
    environment:
      - DB_TYPE=postgresdb
      - DB_POSTGRESDB_HOST=postgres
      - DB_POSTGRESDB_PORT=5432
      - DB_POSTGRESDB_DATABASE=n8n
      - DB_POSTGRESDB_USER=${POSTGRES_USER}
      - DB_POSTGRESDB_PASSWORD=${POSTGRES_PASSWORD}
      - N8N_ENCRYPTION_KEY=${N8N_ENCRYPTION_KEY}
      - WEBHOOK_URL=${WEBHOOK_URL}
      - EXECUTIONS_PROCESS=main
      - N8N_LOG_LEVEL=info
      - N8N_METRICS=true
    volumes:
      - n8n_data:/home/node/.n8n
    depends_on:
      postgres:
        condition: service_healthy

  pgadmin:
    image: dpage/pgadmin4:latest
    restart: always
    environment:
      PGADMIN_DEFAULT_EMAIL: admin@collections.local
      PGADMIN_DEFAULT_PASSWORD: admin
    ports:
      - "5050:80"
    depends_on:
      - postgres

volumes:
  postgres_data:
  n8n_data:
```

- [ ] **Step 2: Commit**

```
Git Bash: git add docker-compose.yml
Git Bash: git commit -m "feat: add docker-compose for n8n + postgres + pgadmin"
```

---

## Task 2: Create .env files

**Files:**
- Create: `.env.example`
- Create: `.env` (local only, never committed)
- Modify: `.gitignore`

- [ ] **Step 1: Write .env.example**

```bash
# Postgres
POSTGRES_USER=n8n
POSTGRES_PASSWORD=change_me_in_dot_env

# n8n
# Generate with: python3 -c "import secrets; print(secrets.token_hex(32))"
N8N_ENCRYPTION_KEY=replace_with_32_byte_hex_string

# Set to your ngrok URL after running: ngrok http 5678
# Example: https://abc123.ngrok-free.app
WEBHOOK_URL=https://your-ngrok-url.ngrok-free.app

# n8n API key — created in n8n UI at Settings > API after first login
# Used by the workflow import script in Plan 2
N8N_API_KEY=replace_after_n8n_first_login
```

- [ ] **Step 2: Create your local .env (never commit this)**

Copy `.env.example` to `.env` and fill in real values:

```
Git Bash: cp .env.example .env
```

Then edit `.env`:
- `POSTGRES_PASSWORD` — choose any strong password
- `N8N_ENCRYPTION_KEY` — generate with the command shown in the comment
- `WEBHOOK_URL` — leave as placeholder for now; fill in after ngrok is running (Task 6)
- `N8N_API_KEY` — leave as placeholder for now; fill in after n8n first login (Task 5)

- [ ] **Step 3: Add .env to .gitignore**

If `.gitignore` does not exist yet, create it. Add:

```
.env
postgres_data/
n8n_data/
```

- [ ] **Step 4: Commit**

```
Git Bash: git add .env.example .gitignore
Git Bash: git commit -m "feat: add env config and gitignore"
```

---

## Task 3: Create PostgreSQL migration — case_state table

**Files:**
- Create: `postgres/init/01_case_state.sql`

- [ ] **Step 1: Create directory**

```
WSL: mkdir -p postgres/init postgres/migrations
```

- [ ] **Step 2: Write 01_case_state.sql**

```sql
-- Collections Orchestration: core case state table
-- Every sub-workflow reads from and writes to this table.
-- Schema will evolve — add columns via postgres/migrations/ files.

CREATE TABLE IF NOT EXISTS case_state (
  -- IDENTITY
  id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  loan_id                 VARCHAR NOT NULL,
  customer_name           VARCHAR,
  customer_phone          VARCHAR,
  customer_whatsapp       VARCHAR,
  emi_amount              NUMERIC(12,2),
  emi_due_date            DATE,

  -- PHASE TRACKING
  case_status             VARCHAR NOT NULL DEFAULT 'PRE_DUE',
  current_phase           INT DEFAULT 1,
  created_at              TIMESTAMPTZ DEFAULT now(),
  updated_at              TIMESTAMPTZ DEFAULT now(),

  -- BOUNCE DATA (written by wf_bounce_detection)
  nach_return_code        VARCHAR,
  bounce_date             TIMESTAMPTZ,
  risk_priority           VARCHAR DEFAULT 'NORMAL',
  delinquency_flag        BOOLEAN DEFAULT FALSE,

  -- REASON DISCOVERY (written by wf_voice_bot_bounce)
  reason_code             VARCHAR,
  voice_call_summary      TEXT,
  payment_link_url        VARCHAR,
  payment_link_expiry     TIMESTAMPTZ,

  -- OCR EVIDENCE (written by wf_ocr_screenshot)
  ocr_extracted_text      TEXT,
  ocr_bank_detected       VARCHAR,
  ocr_classification      VARCHAR,
  ocr_confidence          FLOAT,
  ocr_screenshot_s3_url   VARCHAR,

  -- FIELD RESOLUTION (written by wf_field_recommend + wf_field_collection)
  field_agent_name        VARCHAR,
  field_agent_distance_km FLOAT,
  field_slot_time         TIMESTAMPTZ,
  supervisor_approved_by  VARCHAR,
  supervisor_approved_at  TIMESTAMPTZ,
  supervisor_resume_token VARCHAR,
  field_status            VARCHAR DEFAULT 'PENDING',
  field_collected_at      TIMESTAMPTZ,
  field_receipt_number    VARCHAR,

  -- NACH REHAB (written by wf_case_analysis + wf_tele_rehab)
  ai_resolution_path      VARCHAR,
  ai_case_summary         TEXT,
  tele_caller_name        VARCHAR,
  new_nach_bank           VARCHAR,
  new_nach_account_last4  VARCHAR,
  new_nach_mandate_type   VARCHAR,
  new_nach_status         VARCHAR,

  -- NEXT CYCLE (written by wf_next_cycle_monitor)
  next_cycle_due_date     DATE,
  next_cycle_commitment   VARCHAR,
  next_cycle_nach_result  VARCHAR DEFAULT 'PENDING',
  case_closed_at          TIMESTAMPTZ
);

-- Orchestrator routes on case_status — keep this fast
CREATE INDEX IF NOT EXISTS idx_case_state_status  ON case_state(case_status);
-- Sub-workflows look up by loan_id from incoming webhook payloads
CREATE INDEX IF NOT EXISTS idx_case_state_loan_id ON case_state(loan_id);

-- Auto-update updated_at on any row change
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_case_state_updated_at
  BEFORE UPDATE ON case_state
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
```

- [ ] **Step 3: Commit**

```
Git Bash: git add postgres/init/01_case_state.sql
Git Bash: git commit -m "feat: add case_state schema migration"
```

---

## Task 4: Create PostgreSQL migrations — stub tables + seed data

**Files:**
- Create: `postgres/init/02_stub_tables.sql`
- Create: `postgres/init/03_seed.sql`

> These tables are temporary stubs. Every workflow that reads from them has its n8n node tagged `# STUB: replace with [system] API`. See the stub dependency map in the design spec.

- [ ] **Step 1: Write 02_stub_tables.sql**

```sql
-- STUB: loan_accounts — replace with real loan DB / CRM API calls in production
-- Workflows that read this: wf_pre_due_sms, wf_pre_due_voice,
--   wf_bounce_detection, wf_next_cycle_monitor
CREATE TABLE IF NOT EXISTS loan_accounts (
  loan_id             VARCHAR PRIMARY KEY,
  customer_name       VARCHAR NOT NULL,
  customer_phone      VARCHAR NOT NULL,
  customer_whatsapp   VARCHAR,
  emi_amount          NUMERIC(12,2) NOT NULL,
  emi_due_date        DATE NOT NULL,
  nach_bank           VARCHAR,
  nach_account_last4  VARCHAR,
  created_at          TIMESTAMPTZ DEFAULT now()
);

-- STUB: field_agents — replace with field agent mobile app backend API in production
-- Workflows that read this: wf_field_recommend, wf_field_collection
-- field_agent_distance_km is computed manually here;
--   production replacement: Google Maps / AWS Location Distance Matrix API
CREATE TABLE IF NOT EXISTS field_agents (
  agent_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name            VARCHAR NOT NULL,
  lat             FLOAT,
  lng             FLOAT,
  available       BOOLEAN DEFAULT TRUE,
  current_case_id UUID REFERENCES case_state(id),
  created_at      TIMESTAMPTZ DEFAULT now()
);
```

- [ ] **Step 2: Write 03_seed.sql**

```sql
-- Seed: Prem Kumar's loan (the demo scenario)
INSERT INTO loan_accounts
  (loan_id, customer_name, customer_phone, customer_whatsapp,
   emi_amount, emi_due_date, nach_bank, nach_account_last4)
VALUES
  ('LOAN-PK-2024-001', 'Prem Kumar', '+919876543210', '+919876543210',
   12400.00, '2024-01-15', 'HDFC', '1234')
ON CONFLICT (loan_id) DO NOTHING;

-- Seed: Field agent Ramesh (2.3 km from Prem's address — hardcoded for demo)
-- lat/lng below are example Bengaluru coordinates; update to match Prem's CRM address
INSERT INTO field_agents (name, lat, lng, available)
VALUES ('Ramesh', 12.9716, 77.5946, true)
ON CONFLICT DO NOTHING;
```

- [ ] **Step 3: Commit**

```
Git Bash: git add postgres/init/02_stub_tables.sql postgres/init/03_seed.sql
Git Bash: git commit -m "feat: add stub tables and Prem Kumar seed data"
```

---

## Task 5: Start containers and verify

- [ ] **Step 1: Start Docker Compose (from repo root)**

```
Git Bash: docker compose up -d
```

Expected output: Three containers created and started (postgres, n8n, pgadmin). No errors.

- [ ] **Step 2: Check all containers are running**

```
Git Bash: docker compose ps
```

Expected: All three services show `running` or `Up`.

- [ ] **Step 3: Verify Postgres init scripts ran**

```
Git Bash: docker compose exec postgres psql -U n8n -d n8n -c "\dt"
```

Expected output — all five tables present:
```
            List of relations
 Schema |      Name      | Type  | Owner
--------+----------------+-------+-------
 public | case_state     | table | n8n
 public | field_agents   | table | n8n
 public | loan_accounts  | table | n8n
 public | ...n8n tables  | table | n8n
```

- [ ] **Step 4: Verify seed data**

```
Git Bash: docker compose exec postgres psql -U n8n -d n8n -c "SELECT loan_id, customer_name, emi_amount FROM loan_accounts;"
```

Expected:
```
      loan_id       | customer_name | emi_amount
--------------------+---------------+------------
 LOAN-PK-2024-001  | Prem Kumar    |   12400.00
```

```
Git Bash: docker compose exec postgres psql -U n8n -d n8n -c "SELECT name, available FROM field_agents;"
```

Expected:
```
  name  | available
--------+-----------
 Ramesh | t
```

- [ ] **Step 5: Verify case_state index exists**

```
Git Bash: docker compose exec postgres psql -U n8n -d n8n -c "\d case_state"
```

Expected: Table shows all columns including `case_status` (default `PRE_DUE`) and triggers section shows `trg_case_state_updated_at`.

- [ ] **Step 6: Open n8n UI**

Open in browser: `http://localhost:5678`

Expected: n8n setup screen or login screen loads. Complete initial setup (create admin account). **Save the email and password you use.**

- [ ] **Step 7: Open pgAdmin**

Open in browser: `http://localhost:5050`

Login with: `admin@collections.local` / `admin`

Add server:
- Name: `n8n-local`
- Host: `postgres`
- Port: `5432`
- Database: `n8n`
- Username / Password: from your `.env` file

Verify you can browse the `case_state` table in pgAdmin.

---

## Task 6: Set up ngrok

> ngrok is required so that Sarvam AI's callback, WhatsApp inbound webhook, and the supervisor approval form can reach `localhost:5678` during local demo.

- [ ] **Step 1: Install ngrok (WSL)**

```
WSL: curl -sSL https://ngrok-agent.s3.amazonaws.com/ngrok.asc | sudo tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null
WSL: echo "deb https://ngrok-agent.s3.amazonaws.com buster main" | sudo tee /etc/apt/sources.list.d/ngrok.list
WSL: sudo apt update && sudo apt install ngrok
```

Or download the binary directly from https://ngrok.com/download and place it on your PATH.

- [ ] **Step 2: Authenticate ngrok (one-time)**

Sign up at https://ngrok.com, get your auth token, then:

```
WSL: ngrok config add-authtoken YOUR_TOKEN_HERE
```

- [ ] **Step 3: Start ngrok tunnel**

```
WSL: ngrok http 5678
```

Expected output contains a line like:
```
Forwarding  https://abc123.ngrok-free.app -> http://localhost:5678
```

Copy the `https://abc123.ngrok-free.app` URL.

- [ ] **Step 4: Update .env with ngrok URL**

Edit `.env`:
```
WEBHOOK_URL=https://abc123.ngrok-free.app
```

- [ ] **Step 5: Restart n8n to pick up new WEBHOOK_URL**

```
Git Bash: docker compose restart n8n
```

- [ ] **Step 6: Verify webhook URL is active**

Open: `https://abc123.ngrok-free.app` in browser. Should show n8n login page. This confirms the tunnel is working.

> **Note:** ngrok free tier generates a new URL every restart. Each time you restart ngrok, update `WEBHOOK_URL` in `.env` and restart n8n. In production, this is replaced by a real domain — ngrok is removed entirely.

---

## Task 7: Configure n8n credentials

> Credentials are entered in the n8n UI and stored encrypted in Postgres (using `N8N_ENCRYPTION_KEY`). Never put API keys in workflow JSON files or environment variables.

- [ ] **Step 1: Open n8n Credentials page**

In n8n UI: click Settings (gear icon) → Credentials → Add Credential

- [ ] **Step 2: Add PostgreSQL credential**

Type: `Postgres`
- Name: `Collections Postgres`
- Host: `postgres`
- Port: `5432`
- Database: `n8n`
- User: value from your `.env` `POSTGRES_USER`
- Password: value from your `.env` `POSTGRES_PASSWORD`

Click "Test Connection" — should show green ✓.

- [ ] **Step 3: Add AWS credential**

Type: `AWS`
- Name: `Collections AWS`
- Region: your AWS region (e.g. `ap-south-1` for Mumbai)
- Access Key ID: your AWS access key
- Secret Access Key: your AWS secret

- [ ] **Step 4: Add Twilio credential**

Type: `Twilio API`
- Name: `Collections Twilio`
- Account SID: from Twilio console
- Auth Token: from Twilio console

- [ ] **Step 5: Add Sarvam AI credential**

> SWAPPABLE — voice bot vendor may change. Name the credential generically.

Type: `Header Auth` (generic HTTP auth)
- Name: `Voice Bot API (Sarvam AI)` 
- Header Name: `api-subscription-key`
- Header Value: your Sarvam AI API key

- [ ] **Step 6: Add Razorpay credential**

Type: `HTTP Basic Auth` (Razorpay uses Basic auth with key_id:key_secret)
- Name: `Collections Razorpay`
- User: your Razorpay Key ID
- Password: your Razorpay Key Secret

- [ ] **Step 7: Get n8n API key (needed for Plan 2 import script)**

In n8n UI: Settings → API → Create API Key
- Name: `local-import`
- Copy the key

Edit `.env`:
```
N8N_API_KEY=paste_the_key_here
```

---

## Task 8: Smoke test — full stack connectivity

- [ ] **Step 1: Verify n8n can query case_state via Postgres credential**

In n8n UI:
1. Create a new workflow (don't save)
2. Add a `Postgres` node
3. Set credential to `Collections Postgres`
4. Operation: Execute Query
5. Query: `SELECT COUNT(*) FROM case_state;`
6. Click "Execute node"

Expected result: `[{ "count": "0" }]` — table is empty, connection works.

Delete this test workflow (don't save).

- [ ] **Step 2: Verify n8n can reach AWS (Textract region)**

In n8n UI:
1. Create a new workflow (don't save)
2. Add an `HTTP Request` node
3. URL: `https://textract.ap-south-1.amazonaws.com/` (replace region if different)
4. Method: GET
5. Authentication: `Predefined Credential Type` → `AWS`
6. Click "Execute node"

Expected: HTTP 404 or 400 response (not a connection error). A 404 from AWS means the endpoint is reachable and AWS auth is being sent. Connection works.

Delete this test workflow.

- [ ] **Step 3: Verify ngrok tunnel passes webhook**

In n8n UI:
1. Create a new workflow (don't save)
2. Add a `Webhook` node
3. Path: `/test-connectivity`
4. Click "Listen for Test Event"

In a new terminal:
```
WSL: curl -X POST https://your-ngrok-url.ngrok-free.app/webhook-test/test-connectivity -H "Content-Type: application/json" -d '{"ping":"pong"}'
```

Expected: n8n shows the received payload `{"ping":"pong"}`.

Delete this test workflow.

---

## Task 9: Final commit and repo cleanup

- [ ] **Step 1: Verify repo state**

```
Git Bash: git status
```

Expected: Only `.env` is untracked (everything else is committed or listed in `.gitignore`).

- [ ] **Step 2: Confirm .env is not tracked**

```
Git Bash: git ls-files .env
```

Expected: no output (file is gitignored).

- [ ] **Step 3: Add postgres/migrations placeholder**

```
Git Bash: touch postgres/migrations/.gitkeep
Git Bash: git add postgres/migrations/.gitkeep
Git Bash: git commit -m "chore: add migrations directory for future schema changes"
```

- [ ] **Step 4: Final status check**

```
Git Bash: git log --oneline -6
```

Expected (roughly):
```
abc1234  chore: add migrations directory for future schema changes
def5678  feat: add stub tables and Prem Kumar seed data
ghi9012  feat: add case_state schema migration
jkl3456  feat: add env config and gitignore
mno7890  feat: add docker-compose for n8n + postgres + pgadmin
```

---

## Verification Checklist (run before declaring Plan 1 complete)

- [ ] `docker compose ps` shows all three services `Up`
- [ ] `http://localhost:5678` loads n8n UI — can log in
- [ ] `http://localhost:5050` loads pgAdmin — can browse `case_state` table
- [ ] `case_state` has all columns from the spec data model
- [ ] `loan_accounts` has Prem Kumar row
- [ ] `field_agents` has Ramesh row
- [ ] Postgres credential in n8n: test connection ✓
- [ ] AWS credential in n8n: added (Textract smoke test passed)
- [ ] Twilio credential in n8n: added
- [ ] Sarvam AI credential in n8n: added (tagged SWAPPABLE)
- [ ] Razorpay credential in n8n: added
- [ ] n8n API key saved in `.env`
- [ ] ngrok tunnel active — webhook smoke test passed
- [ ] `.env` not committed to git

---

## What Comes Next: Plan 2 — Workflows

Plan 2 will create all 11 n8n workflows (10 sub-workflows + 1 Orchestrator) as JSON files in `n8n/workflows/` and import them via the n8n API. Prerequisite: Plan 1 fully complete.

Key workflows in Plan 2:
1. `wf_pre_due_sms` — Twilio SMS via Postgres loan lookup
2. `wf_pre_due_voice` — Sarvam AI outbound call
3. `wf_bounce_detection` — parallel fan-out (Split → Risk update + Engagement SMS)
4. `wf_voice_bot_bounce` — reason discovery + Razorpay link
5. `wf_ocr_screenshot` — AWS Textract pipeline
6. `wf_field_recommend` — geo-match + Wait node (human-in-loop)
7. `wf_field_collection` — field dispatch + WhatsApp receipt
8. `wf_case_analysis` — AWS Bedrock (Claude) case thread analysis
9. `wf_tele_rehab` — tele brief + e-mandate Wait node
10. `wf_next_cycle_monitor` — next cycle SMS + NACH success path
11. `orchestrator` — Switch node routing all events to sub-workflows
