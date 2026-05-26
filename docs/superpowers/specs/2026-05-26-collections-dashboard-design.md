# Collections Dashboard — Design Spec
**Date:** 2026-05-26
**Status:** Approved

---

## 1. Overview

A polished, investor-quality collections dashboard for the Collections Team loan collections orchestration system. Replaces raw curl commands and DB queries with a real product interface. Serves three user types from one app: ops manager (case overview), supervisor (field dispatch approval), tele-caller (e-mandate submission), and client/investor (visual proof of the system working).

Built with React + Vite + TypeScript + Tailwind CSS (no component library). FastAPI backend. Both run in Docker with hot reload. No auth for now.

---

## 2. Architecture

### 2.1 Data Sources

The FastAPI backend bridges two systems:

| Source | Used for |
|---|---|
| PostgreSQL `case_state` table | All case data, metrics, activity feed |
| n8n Execution API (`GET /api/v1/executions`) | Node-level execution status for Workflow Visualizer |

### 2.2 Project Structure

```
collection-orchestration-n8n/
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx          # / — metrics + case list
│   │   │   ├── CaseDetail.tsx         # /cases/:loan_id
│   │   │   ├── SupervisorApproval.tsx # /cases/:loan_id/approve
│   │   │   ├── TeleCaller.tsx         # /cases/:loan_id/tele
│   │   │   ├── Approvals.tsx          # /approvals
│   │   │   ├── Activity.tsx           # /activity
│   │   │   └── Executions.tsx         # /executions
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   │   ├── Shell.tsx          # top bar + left nav wrapper
│   │   │   │   ├── TopBar.tsx         # 52px header with last-updated
│   │   │   │   └── Nav.tsx            # 200px left nav
│   │   │   ├── cards/
│   │   │   │   ├── MetricCard.tsx     # single stat card
│   │   │   │   ├── EvidenceCard.tsx   # collapsible evidence section
│   │   │   │   └── CaseCard.tsx       # case list row card
│   │   │   ├── StatusBadge.tsx        # coloured pill per case_status
│   │   │   ├── RiskBadge.tsx          # HIGH / NORMAL pill
│   │   │   ├── ConfidenceBar.tsx      # 4px progress bar
│   │   │   ├── PhaseTimeline.tsx      # 5-phase left sidebar in CaseDetail
│   │   │   └── WorkflowVisualizer.tsx # node-graph from n8n execution data
│   │   ├── hooks/
│   │   │   ├── usePolling.ts          # generic polling hook (5s interval)
│   │   │   ├── useCases.ts            # GET /api/cases
│   │   │   ├── useCase.ts             # GET /api/cases/:loan_id
│   │   │   └── useExecution.ts        # GET /api/cases/:loan_id/execution
│   │   ├── types/
│   │   │   └── index.ts               # TypeScript interfaces matching DB columns
│   │   ├── lib/
│   │   │   └── api.ts                 # base fetch wrapper (VITE_API_URL)
│   │   ├── App.tsx                    # React Router routes
│   │   └── main.tsx
│   ├── Dockerfile
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   └── package.json
│
├── backend/
│   ├── routers/
│   │   ├── cases.py      # GET /api/cases, GET /api/cases/{loan_id}
│   │   ├── metrics.py    # GET /api/metrics
│   │   ├── activity.py   # GET /api/activity
│   │   ├── execution.py  # GET /api/cases/{loan_id}/execution
│   │   └── actions.py    # POST approve-field, submit-emandate
│   ├── db.py             # asyncpg pool, single connection to Postgres
│   ├── n8n_client.py     # httpx wrapper around n8n API
│   ├── main.py           # FastAPI app, CORS, router registration
│   ├── requirements.txt
│   └── Dockerfile
│
└── docker-compose.yml    # updated with frontend + backend services
```

### 2.3 Docker Services (additions to existing docker-compose.yml)

```yaml
frontend:
  build: ./frontend
  ports: ["5173:5173"]
  volumes:
    - ./frontend:/app
    - /app/node_modules        # keep node_modules inside container
  command: npm run dev -- --host 0.0.0.0
  environment:
    - VITE_API_URL=http://localhost:8000
  depends_on: [backend]

backend:
  build: ./backend
  ports: ["8000:8000"]
  volumes:
    - ./backend:/app           # uvicorn --reload watches this
  command: uvicorn main:app --reload --host 0.0.0.0 --port 8000
  environment:
    DATABASE_URL: postgresql://n8n:n8n@postgres:5432/n8n
    N8N_BASE_URL: http://n8n:5678
    N8N_API_KEY: ${N8N_API_KEY}
  depends_on: [postgres]
```

Hot reload: Vite HMR via volume mount. Uvicorn `--reload` via volume mount. No container restarts on code changes.

---

## 3. Backend API

### 3.1 Endpoints

| Method | Path | Returns |
|---|---|---|
| GET | `/api/cases` | Array of case summaries (key columns only) |
| GET | `/api/cases/{loan_id}` | Full case row (all 42 columns) |
| GET | `/api/metrics` | `{total, by_status, high_risk, closed_this_week}` |
| GET | `/api/activity` | Derived event list from case timestamps |
| GET | `/api/cases/{loan_id}/execution` | Latest n8n execution with per-node status |
| GET | `/api/executions` | Recent n8n executions (last 50) |
| POST | `/api/cases/{loan_id}/approve-field` | Calls n8n supervisor-approve webhook |
| POST | `/api/cases/{loan_id}/submit-emandate` | Calls n8n emandate-submitted webhook |

### 3.2 Case Summary Object (`GET /api/cases`)

```json
{
  "loan_id": "LOAN-PK-2024-001",
  "customer_name": "Prem Kumar",
  "customer_phone": "+910000000000",
  "emi_amount": 12400.00,
  "case_status": "FIELD_PENDING",
  "risk_priority": "HIGH",
  "bounce_date": "2026-05-26T00:30:00Z",
  "days_since_bounce": 2,
  "created_at": "2026-05-24T06:00:00Z",
  "updated_at": "2026-05-26T07:00:00Z"
}
```

### 3.3 Execution Object (`GET /api/cases/{loan_id}/execution`)

Fetches the most recent n8n execution where the workflow name matches a known workflow. Returns:

```json
{
  "execution_id": 100,
  "workflow_name": "wf_ocr_screenshot",
  "status": "success",
  "started_at": "2026-05-26T07:07:30Z",
  "duration_ms": 4200,
  "nodes": [
    { "name": "WhatsApp Inbound",         "status": "ok",      "error": null },
    { "name": "Extract Image URL",         "status": "ok",      "error": null },
    { "name": "Send Receipt Acknowledgment","status": "ok",      "error": null },
    { "name": "Find Case by Phone",        "status": "ok",      "error": null },
    { "name": "Download Screenshot",       "status": "ok",      "error": null },
    { "name": "Run Rekognition OCR",       "status": "ok",      "error": null },
    { "name": "LLM OCR Analysis",          "status": "ok",      "error": null },
    { "name": "Confidence Check",          "status": "ok",      "error": null },
    { "name": "Write OCR Evidence",        "status": "ok",      "error": null },
    { "name": "Trigger Field Recommend",   "status": "ok",      "error": null }
  ]
}
```

Node status values: `"ok"` | `"error"` | `"not_run"`.

### 3.4 Activity Derivation (`GET /api/activity`)

Activity events are derived from case_state column timestamps — no separate events table needed:

```python
events = []
if row.bounce_date:      events.append(("NACH bounced", row.bounce_date))
if row.voice_call_summary: events.append(("Voice call completed", row.updated_at))
if row.ocr_confidence:   events.append(("OCR confirmed", row.updated_at))
if row.supervisor_approved_at: events.append(("Supervisor approved", row.supervisor_approved_at))
if row.field_receipt_number:   events.append(("Cash collected", row.updated_at))
if row.ai_resolution_path:     events.append(("AI analysis complete", row.updated_at))
if row.new_nach_bank:          events.append(("E-mandate submitted", row.updated_at))
if row.case_closed_at:         events.append(("Case closed", row.case_closed_at))
```

---

## 4. Frontend

### 4.1 Design Language (no shadcn, pure Tailwind)

**No component library. Every component is hand-built with Tailwind utility classes.**

```
Border radius:
  Cards           rounded-lg   (8px)
  Badges/pills    rounded      (4px)
  Buttons         rounded-md   (6px)
  Inputs          rounded-md   (6px)

Borders:
  Cards           border border-gray-200
  Table/list rows border-b border-gray-100
  Left nav active border-l-2 border-indigo-600
  Inputs          border border-gray-300, focus:border-indigo-500

Shadows: NONE on cards — border only
Background: bg-gray-50 (page), bg-white (cards, nav, top bar)

Spacing scale (only these values):
  4px 8px 12px 16px 20px 24px 32px 48px

Typography:
  Page title      text-base font-semibold text-gray-900     (16px 600)
  Section label   text-xs font-medium text-gray-500 uppercase tracking-widest (11px)
  Table header    text-xs font-medium text-gray-500 uppercase tracking-wide
  Body            text-sm text-gray-700                     (14px)
  Data value      text-sm font-medium text-gray-900         (14px 500)
  Secondary       text-xs text-gray-400                     (12px)

Accent: indigo-600 (#4F46E5) for primary actions, active nav, links
Font: font-['Helvetica_Neue',_Helvetica,_Arial,_sans-serif] set on <html>
```

**Card pattern** — used everywhere:
```html
<div class="bg-white border border-gray-200 rounded-lg p-5">
  ...
</div>
```

### 4.2 Status Badge Colours

```
PRE_DUE           bg-gray-100  text-gray-600
BOUNCED           bg-red-100   text-red-600
REASON_DISCOVERED bg-amber-100 text-amber-700
OCR_CONFIRMED     bg-yellow-100 text-yellow-700
FIELD_PENDING     bg-blue-100  text-blue-700
FIELD_DISPATCHED  bg-blue-100  text-blue-800
COLLECTED         bg-teal-100  text-teal-700
REHAB_ALLOCATED   bg-violet-100 text-violet-700
NACH_REREGISTERED bg-violet-100 text-violet-800
NEXT_CYCLE        bg-green-100 text-green-700
CLOSED            bg-green-200 text-green-800
```

### 4.3 Live Polling

A single `usePolling(fn, intervalMs)` hook drives all live data. Default interval: 5000ms. The `lastUpdated` timestamp in the top bar shows how stale the data is. No websockets needed.

### 4.4 Routes (React Router v6)

```
/                            → Dashboard (metrics + case list)
/cases/:loan_id              → Case Detail
/cases/:loan_id/approve      → Supervisor Approval
/cases/:loan_id/tele         → Tele-caller Dashboard
/approvals                   → Approvals Queue
/activity                    → Activity Feed
/executions                  → Execution Log
```

---

## 5. Pages

### 5.1 Dashboard `/`

Layout: full-width, no left content constraint.

- **Metrics bar:** 4 `MetricCard` components in a row (`grid grid-cols-4 gap-4`). Each card: label, large number, subtle secondary detail. Cards: `bg-white border border-gray-200 rounded-lg p-5`.
- **Case list:** Table inside a card. Columns: Loan ID, Customer, EMI, Status, Risk, Days since bounce, Last updated. Sortable by Status and Risk (client-side). Filter pills for status above the table. Clicking a row navigates to `/cases/:loan_id`.
- Row highlight: `hover:bg-gray-50` on table rows. HIGH risk rows get a subtle `border-l-2 border-red-400` left accent.
- Polling: 5s refresh.

### 5.2 Case Detail `/cases/:loan_id`

Two-column layout: `grid grid-cols-[280px_1fr] gap-6`.

**Left column — Phase Timeline (`PhaseTimeline.tsx`):**
- 5 phase cards stacked. Each phase: phase name, status icon (✓ done / ● active / ○ pending), list of sub-steps derived from DB column presence.
- Active phase card has `border-l-2 border-indigo-600`.
- If case is `FIELD_PENDING`, a primary button "Approve Dispatch" links to `/cases/:loan_id/approve`.
- If case is `REHAB_ALLOCATED`, a primary button "Tele Dashboard" links to `/cases/:loan_id/tele`.

**Right column — Evidence cards (stacked):**
Each evidence group is its own `EvidenceCard` — visible only if its data is populated:
- **Bounce:** return code, date, payment link button
- **Voice Call:** reason code, confidence badge, transcript text (truncated with expand), S3 recording URL as play link
- **OCR Screenshot:** bank detected, classification, confidence with `ConfidenceBar`, extracted text
- **AI Analysis:** resolution path badge, case summary paragraph
- **Field Resolution:** agent name, distance, slot time, receipt number, supervisor name + time
- **New NACH:** bank, account last 4, mandate type, status

**Workflow Visualizer (full width, below both columns):**
See Section 5.8.

### 5.3 Supervisor Approval `/cases/:loan_id/approve`

Standalone page — no left nav shown (clean, focused). Centered card `max-w-lg mx-auto`.

Content: customer info header, evidence summary (reason code, OCR result, confidence), recommended agent card, two buttons (Approve / Reject). On approve: `POST /api/cases/:loan_id/approve-field`. Shows success state inline — no redirect. If already approved, shows "Approved by [name] at [time]" with a green check instead of buttons.

### 5.4 Tele-caller Dashboard `/cases/:loan_id/tele`

Standalone page. Centered card `max-w-lg mx-auto`.

Content: AI brief card (full text), e-mandate form (bank dropdown, account last 4 input, mandate type dropdown, caller name input), submit button. On submit: `POST /api/cases/:loan_id/submit-emandate`. Shows success state inline. If already submitted, shows submitted details read-only.

### 5.5 Approvals Queue `/approvals`

Two sections (one per action type):
- **Awaiting Field Approval** — cases where `case_status = FIELD_PENDING`: table with customer, EMI, agent recommended, "Review →" button linking to approval page.
- **Awaiting E-Mandate** — cases where `case_status = REHAB_ALLOCATED`: table with customer, AI resolution path, "Tele Dashboard →" button.

Each section is a card. Empty sections show a short "No pending items" state.

### 5.6 Activity Feed `/activity`

Single card. Events grouped by date (Today / Yesterday / date). Each event row: timestamp (left, monospace, `text-xs text-gray-400`), loan_id chip (indigo, `text-xs font-mono`), event description. Clicking the loan_id chip navigates to Case Detail. Sorted newest-first. Shows last 100 events across all cases. Polling: 10s.

### 5.7 Executions `/executions`

Single card. Table: `#`, workflow name, status icon, started at, duration. Rows are clickable — expands inline to show per-node status for that execution (same node list format as the Workflow Visualizer). Error rows: `bg-red-50`. Polling: 5s.

### 5.8 Workflow Visualizer (`WorkflowVisualizer.tsx`)

Used in Case Detail (below the two columns) and in Executions (as an inline expansion).

**Data:** calls `GET /api/cases/:loan_id/execution` which fetches the latest n8n execution and returns per-node status.

**Layout:** horizontal scrollable container. Nodes rendered left-to-right in execution order. Each node is a card:

```
┌─────────────────┐
│  WhatsApp       │    ← node name (truncated at 14 chars)
│  Inbound        │
│  ✓              │    ← status icon
└─────────────────┘
```

Node card dimensions: `w-32 min-h-16`. Connected by `1px` lines (`border-gray-300`).

Node card colours by status:
```
ok       bg-white border-green-300   icon: ✓ text-green-600
error    bg-red-50 border-red-400    icon: ✗ text-red-600    + error tooltip on hover
not_run  bg-gray-50 border-gray-200  icon: — text-gray-400
```

Error nodes show the error message in a tooltip on hover (or inline below the node name). The currently active workflow name and "last run N seconds ago" shown as a header above the graph.

---

## 6. Workflow Visualizer — n8n Execution Mapping

The backend `n8n_client.py` fetches the latest execution from n8n's API:

```
GET /api/v1/executions?limit=20
```

It finds the most recent execution where `workflowData.name` matches a known workflow name that processed this `loan_id`. It parses `data.resultData.runData` — a dict of `{node_name: [{error, data}]}`. Nodes not present in `runData` are `not_run`. Nodes with `error` field set are `error`. All others are `ok`.

The node order for display comes from the workflow JSON files in `n8n/workflows/` — the backend reads these at startup to know the canonical node order per workflow.

---

## 7. Constraints

- No shadcn/ui or any component library. Pure Tailwind + hand-built components.
- No auth. All pages are publicly accessible.
- Font: Helvetica Neue stack, set globally on `<html>`.
- All API calls go through FastAPI — frontend has a single `VITE_API_URL` base.
- Backend connects to existing Postgres and n8n services via Docker network.
- Hot reload: Vite HMR (frontend), uvicorn `--reload` (backend).
- Polling interval: 5s for case data, 10s for activity. No websockets.
- No gradients, no heavy shadows. Cards use `border border-gray-200` only.
- No external icon library — use Unicode symbols (✓ ✗ ● ○ →) or inline SVGs for the handful of icons needed.
