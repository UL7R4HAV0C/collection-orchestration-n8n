# Collections Dashboard — Plan 2: Frontend

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a polished React+Vite+TypeScript+Tailwind dashboard with 7 views: Dashboard, Case Detail, Supervisor Approval, Tele-caller, Approvals Queue, Activity Feed, and Executions.

**Architecture:** Single-page app with React Router v6. All data fetched from `http://localhost:8000` (Plan 1 backend). Polling via a shared `usePolling` hook at 5s/10s intervals. Pure Tailwind utility classes — no component library. Card-based design throughout.

**Tech Stack:** React 18, Vite 5, TypeScript 5, Tailwind CSS 3, React Router v6. No shadcn, no icon library. Unicode symbols for icons.

**Prerequisite:** Plan 1 backend must be running (`docker compose up backend`). The frontend container handles its own build.

---

## File Map

| File | Action | Purpose |
|---|---|---|
| `frontend/index.html` | Create | HTML entry point |
| `frontend/vite.config.ts` | Create | Vite config with React plugin |
| `frontend/tailwind.config.ts` | Create | Tailwind config with content paths |
| `frontend/postcss.config.js` | Create | PostCSS for Tailwind |
| `frontend/tsconfig.json` | Create | TypeScript config |
| `frontend/src/main.tsx` | Create | React DOM render |
| `frontend/src/index.css` | Create | Tailwind directives + font |
| `frontend/src/App.tsx` | Create | React Router routes |
| `frontend/src/types/index.ts` | Create | All TypeScript interfaces |
| `frontend/src/lib/api.ts` | Create | Base fetch wrapper |
| `frontend/src/hooks/usePolling.ts` | Create | Generic polling hook |
| `frontend/src/hooks/useCases.ts` | Create | GET /api/cases with polling |
| `frontend/src/hooks/useCase.ts` | Create | GET /api/cases/:loan_id |
| `frontend/src/hooks/useExecution.ts` | Create | GET /api/cases/:loan_id/execution |
| `frontend/src/components/layout/Shell.tsx` | Create | Page wrapper (top bar + nav + content) |
| `frontend/src/components/layout/TopBar.tsx` | Create | 52px header with last-updated |
| `frontend/src/components/layout/Nav.tsx` | Create | 200px left nav |
| `frontend/src/components/StatusBadge.tsx` | Create | Coloured pill per case_status |
| `frontend/src/components/RiskBadge.tsx` | Create | HIGH / NORMAL pill |
| `frontend/src/components/ConfidenceBar.tsx` | Create | 4px progress bar |
| `frontend/src/components/cards/MetricCard.tsx` | Create | Single stat card |
| `frontend/src/components/cards/EvidenceCard.tsx` | Create | Labelled evidence section card |
| `frontend/src/components/PhaseTimeline.tsx` | Create | 5-phase left sidebar |
| `frontend/src/components/WorkflowVisualizer.tsx` | Create | Node graph from execution data |
| `frontend/src/pages/Dashboard.tsx` | Create | / — metrics + case list |
| `frontend/src/pages/CaseDetail.tsx` | Create | /cases/:loan_id |
| `frontend/src/pages/SupervisorApproval.tsx` | Create | /cases/:loan_id/approve |
| `frontend/src/pages/TeleCaller.tsx` | Create | /cases/:loan_id/tele |
| `frontend/src/pages/Approvals.tsx` | Create | /approvals |
| `frontend/src/pages/Activity.tsx` | Create | /activity |
| `frontend/src/pages/Executions.tsx` | Create | /executions |

---

## Task 1: Vite + Tailwind configuration files

**Files:**
- Create: `frontend/index.html`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tailwind.config.ts`
- Create: `frontend/postcss.config.js`
- Create: `frontend/tsconfig.json`

- [ ] **Step 1: Create `frontend/index.html`**

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Collections Dashboard — Collections Team</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 2: Create `frontend/vite.config.ts`**

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
  },
})
```

- [ ] **Step 3: Create `frontend/tailwind.config.ts`**

```typescript
import type { Config } from 'tailwindcss'

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Helvetica Neue', 'Helvetica', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
}

export default config
```

- [ ] **Step 4: Create `frontend/postcss.config.js`**

```javascript
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
```

- [ ] **Step 5: Create `frontend/tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": false,
    "noUnusedParameters": false
  },
  "include": ["src"]
}
```

- [ ] **Step 6: Commit**

```bash
git add frontend/index.html frontend/vite.config.ts frontend/tailwind.config.ts frontend/postcss.config.js frontend/tsconfig.json
git commit -m "feat: add Vite + Tailwind config files"
```

---

## Task 2: TypeScript types + API lib + hooks

**Files:**
- Create: `frontend/src/types/index.ts`
- Create: `frontend/src/lib/api.ts`
- Create: `frontend/src/hooks/usePolling.ts`
- Create: `frontend/src/hooks/useCases.ts`
- Create: `frontend/src/hooks/useCase.ts`
- Create: `frontend/src/hooks/useExecution.ts`

- [ ] **Step 1: Create `frontend/src/types/index.ts`**

```typescript
export type CaseStatus =
  | 'PRE_DUE'
  | 'BOUNCED'
  | 'REASON_DISCOVERED'
  | 'OCR_CONFIRMED'
  | 'FIELD_PENDING'
  | 'FIELD_DISPATCHED'
  | 'COLLECTED'
  | 'REHAB_ALLOCATED'
  | 'NACH_REREGISTERED'
  | 'NEXT_CYCLE'
  | 'CLOSED'

export type RiskPriority = 'HIGH' | 'NORMAL'
export type NodeStatus = 'ok' | 'error' | 'not_run'

export interface CaseSummary {
  loan_id: string
  customer_name: string | null
  customer_phone: string | null
  emi_amount: number | null
  case_status: CaseStatus
  risk_priority: RiskPriority
  bounce_date: string | null
  days_since_bounce: number | null
  created_at: string
  updated_at: string
}

export interface CaseFull extends CaseSummary {
  id: string
  customer_whatsapp: string | null
  emi_due_date: string | null
  current_phase: number
  nach_return_code: string | null
  delinquency_flag: boolean
  reason_code: string | null
  voice_call_summary: string | null
  voice_recording_s3_url: string | null
  voice_reason_confidence: string | null
  voice_reason_explanation: string | null
  payment_link_url: string | null
  payment_link_expiry: string | null
  ocr_extracted_text: string | null
  ocr_bank_detected: string | null
  ocr_classification: string | null
  ocr_confidence: number | null
  ocr_screenshot_s3_url: string | null
  field_agent_name: string | null
  field_agent_distance_km: number | null
  field_slot_time: string | null
  supervisor_approved_by: string | null
  supervisor_approved_at: string | null
  supervisor_resume_token: string | null
  field_status: string | null
  field_collected_at: string | null
  field_receipt_number: string | null
  ai_resolution_path: string | null
  ai_case_summary: string | null
  tele_caller_name: string | null
  new_nach_bank: string | null
  new_nach_account_last4: string | null
  new_nach_mandate_type: string | null
  new_nach_status: string | null
  next_cycle_due_date: string | null
  next_cycle_nach_result: string | null
  case_closed_at: string | null
}

export interface Metrics {
  total: number
  by_status: Partial<Record<CaseStatus, number>>
  high_risk: number
  closed_this_week: number
}

export interface ActivityEvent {
  loan_id: string
  event: string
  timestamp: string
}

export interface ExecutionNode {
  name: string
  status: NodeStatus
  error: string | null
}

export interface Execution {
  execution_id: number
  workflow_name: string
  status: string
  started_at: string | null
  duration_ms: number | null
  nodes: ExecutionNode[]
}

export interface ExecutionSummary {
  id: number
  workflow_name: string
  status: string
  started_at: string | null
  stopped_at: string | null
}
```

- [ ] **Step 2: Create `frontend/src/lib/api.ts`**

```typescript
const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options?.headers },
    ...options,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`${res.status} ${res.statusText}: ${text}`)
  }
  return res.json() as Promise<T>
}
```

- [ ] **Step 3: Create `frontend/src/hooks/usePolling.ts`**

```typescript
import { useEffect, useRef, useState, useCallback } from 'react'

export function usePolling<T>(
  fetcher: () => Promise<T>,
  intervalMs = 5000
): { data: T | null; error: string | null; lastUpdated: Date | null; refresh: () => void } {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher

  const run = useCallback(async () => {
    try {
      const result = await fetcherRef.current()
      setData(result)
      setLastUpdated(new Date())
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Unknown error')
    }
  }, [])

  useEffect(() => {
    run()
    const id = setInterval(run, intervalMs)
    return () => clearInterval(id)
  }, [run, intervalMs])

  return { data, error, lastUpdated, refresh: run }
}
```

- [ ] **Step 4: Create `frontend/src/hooks/useCases.ts`**

```typescript
import { usePolling } from './usePolling'
import { apiFetch } from '../lib/api'
import type { CaseSummary } from '../types'

export function useCases() {
  return usePolling<CaseSummary[]>(() => apiFetch('/api/cases'), 5000)
}
```

- [ ] **Step 5: Create `frontend/src/hooks/useCase.ts`**

```typescript
import { usePolling } from './usePolling'
import { apiFetch } from '../lib/api'
import type { CaseFull } from '../types'

export function useCase(loanId: string) {
  return usePolling<CaseFull>(() => apiFetch(`/api/cases/${loanId}`), 5000)
}
```

- [ ] **Step 6: Create `frontend/src/hooks/useExecution.ts`**

```typescript
import { usePolling } from './usePolling'
import { apiFetch } from '../lib/api'
import type { Execution } from '../types'

export function useExecution(loanId: string) {
  return usePolling<Execution>(() => apiFetch(`/api/cases/${loanId}/execution`), 10000)
}
```

- [ ] **Step 7: Commit**

```bash
git add frontend/src/types/index.ts frontend/src/lib/api.ts frontend/src/hooks/
git commit -m "feat: add TypeScript types, API lib, and polling hooks"
```

---

## Task 3: Shared components — badges, bar, cards

**Files:**
- Create: `frontend/src/components/StatusBadge.tsx`
- Create: `frontend/src/components/RiskBadge.tsx`
- Create: `frontend/src/components/ConfidenceBar.tsx`
- Create: `frontend/src/components/cards/MetricCard.tsx`
- Create: `frontend/src/components/cards/EvidenceCard.tsx`

- [ ] **Step 1: Create `frontend/src/components/StatusBadge.tsx`**

```tsx
import type { CaseStatus } from '../types'

const styles: Record<CaseStatus, string> = {
  PRE_DUE:           'bg-gray-100 text-gray-600',
  BOUNCED:           'bg-red-100 text-red-600',
  REASON_DISCOVERED: 'bg-amber-100 text-amber-700',
  OCR_CONFIRMED:     'bg-yellow-100 text-yellow-700',
  FIELD_PENDING:     'bg-blue-100 text-blue-700',
  FIELD_DISPATCHED:  'bg-blue-100 text-blue-800',
  COLLECTED:         'bg-teal-100 text-teal-700',
  REHAB_ALLOCATED:   'bg-violet-100 text-violet-700',
  NACH_REREGISTERED: 'bg-violet-100 text-violet-800',
  NEXT_CYCLE:        'bg-green-100 text-green-700',
  CLOSED:            'bg-green-200 text-green-800',
}

const labels: Record<CaseStatus, string> = {
  PRE_DUE:           'Pre-Due',
  BOUNCED:           'Bounced',
  REASON_DISCOVERED: 'Reason Found',
  OCR_CONFIRMED:     'OCR Confirmed',
  FIELD_PENDING:     'Field Pending',
  FIELD_DISPATCHED:  'Dispatched',
  COLLECTED:         'Collected',
  REHAB_ALLOCATED:   'Rehab Allocated',
  NACH_REREGISTERED: 'NACH Re-registered',
  NEXT_CYCLE:        'Next Cycle',
  CLOSED:            'Closed',
}

interface Props {
  status: CaseStatus
}

export function StatusBadge({ status }: Props) {
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${styles[status] ?? 'bg-gray-100 text-gray-600'}`}>
      {labels[status] ?? status}
    </span>
  )
}
```

- [ ] **Step 2: Create `frontend/src/components/RiskBadge.tsx`**

```tsx
interface Props {
  risk: string | null
}

export function RiskBadge({ risk }: Props) {
  if (risk === 'HIGH') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-100 text-red-600">
        HIGH
      </span>
    )
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-gray-100 text-gray-500">
      NORMAL
    </span>
  )
}
```

- [ ] **Step 3: Create `frontend/src/components/ConfidenceBar.tsx`**

```tsx
interface Props {
  value: number  // 0–1
  label?: string
}

export function ConfidenceBar({ value, label }: Props) {
  const pct = Math.round(value * 100)
  const color = pct >= 80 ? 'bg-green-500' : pct >= 60 ? 'bg-yellow-500' : 'bg-red-400'

  return (
    <div className="flex items-center gap-3">
      <div className="flex-1 h-1 bg-gray-100 rounded-full overflow-hidden">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs font-medium text-gray-700 w-8 text-right">{pct}%</span>
      {label && <span className="text-xs text-gray-400">{label}</span>}
    </div>
  )
}
```

- [ ] **Step 4: Create `frontend/src/components/cards/MetricCard.tsx`**

```tsx
interface Props {
  label: string
  value: number | string
  sub?: string
  accent?: boolean
}

export function MetricCard({ label, value, sub, accent }: Props) {
  return (
    <div className={`bg-white border rounded-lg p-5 ${accent ? 'border-red-200' : 'border-gray-200'}`}>
      <p className="text-xs font-medium text-gray-500 uppercase tracking-widest mb-2">{label}</p>
      <p className={`text-2xl font-semibold ${accent ? 'text-red-600' : 'text-gray-900'}`}>{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-1">{sub}</p>}
    </div>
  )
}
```

- [ ] **Step 5: Create `frontend/src/components/cards/EvidenceCard.tsx`**

```tsx
interface Props {
  title: string
  children: React.ReactNode
}

export function EvidenceCard({ title, children }: Props) {
  return (
    <div className="bg-white border border-gray-200 rounded-lg p-5">
      <p className="text-xs font-medium text-gray-500 uppercase tracking-widest mb-3">{title}</p>
      <div className="space-y-2">{children}</div>
    </div>
  )
}
```

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/
git commit -m "feat: add shared components — badges, confidence bar, metric and evidence cards"
```

---

## Task 4: Layout shell

**Files:**
- Create: `frontend/src/components/layout/TopBar.tsx`
- Create: `frontend/src/components/layout/Nav.tsx`
- Create: `frontend/src/components/layout/Shell.tsx`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/index.css`
- Create: `frontend/src/App.tsx`

- [ ] **Step 1: Create `frontend/src/components/layout/TopBar.tsx`**

```tsx
interface Props {
  lastUpdated: Date | null
}

export function TopBar({ lastUpdated }: Props) {
  const ago = lastUpdated
    ? `${Math.floor((Date.now() - lastUpdated.getTime()) / 1000)}s ago`
    : '—'

  return (
    <header className="h-[52px] bg-white border-b border-gray-200 flex items-center justify-between px-6 shrink-0">
      <span className="text-sm font-semibold text-gray-900">
        Collections
      </span>
      <span className="text-xs text-gray-400">Updated {ago}</span>
    </header>
  )
}
```

- [ ] **Step 2: Create `frontend/src/components/layout/Nav.tsx`**

```tsx
import { NavLink } from 'react-router-dom'

const links = [
  { to: '/',            label: 'Cases' },
  { to: '/approvals',   label: 'Approvals' },
  { to: '/activity',    label: 'Activity' },
  { to: '/executions',  label: 'Executions' },
]

export function Nav() {
  return (
    <nav className="w-[200px] bg-white border-r border-gray-200 shrink-0 pt-4">
      {links.map(({ to, label }) => (
        <NavLink
          key={to}
          to={to}
          end={to === '/'}
          className={({ isActive }) =>
            `block px-4 py-2.5 text-sm border-l-2 transition-colors ${
              isActive
                ? 'border-indigo-600 text-indigo-600 font-medium bg-indigo-50'
                : 'border-transparent text-gray-600 hover:text-gray-900 hover:bg-gray-50'
            }`
          }
        >
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
```

- [ ] **Step 3: Create `frontend/src/components/layout/Shell.tsx`**

```tsx
import { TopBar } from './TopBar'
import { Nav } from './Nav'

interface Props {
  children: React.ReactNode
  lastUpdated?: Date | null
  hideNav?: boolean
}

export function Shell({ children, lastUpdated = null, hideNav = false }: Props) {
  return (
    <div className="h-screen flex flex-col bg-gray-50">
      <TopBar lastUpdated={lastUpdated} />
      <div className="flex flex-1 overflow-hidden">
        {!hideNav && <Nav />}
        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>
    </div>
  )
}
```

- [ ] **Step 4: Create `frontend/src/index.css`**

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

html {
  font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
}
```

- [ ] **Step 5: Create `frontend/src/main.tsx`**

```tsx
import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>
)
```

- [ ] **Step 6: Create `frontend/src/App.tsx`** (stub — pages added in later tasks)

```tsx
import { Routes, Route } from 'react-router-dom'
import { Dashboard } from './pages/Dashboard'
import { CaseDetail } from './pages/CaseDetail'
import { SupervisorApproval } from './pages/SupervisorApproval'
import { TeleCaller } from './pages/TeleCaller'
import { Approvals } from './pages/Approvals'
import { Activity } from './pages/Activity'
import { Executions } from './pages/Executions'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Dashboard />} />
      <Route path="/cases/:loanId" element={<CaseDetail />} />
      <Route path="/cases/:loanId/approve" element={<SupervisorApproval />} />
      <Route path="/cases/:loanId/tele" element={<TeleCaller />} />
      <Route path="/approvals" element={<Approvals />} />
      <Route path="/activity" element={<Activity />} />
      <Route path="/executions" element={<Executions />} />
    </Routes>
  )
}
```

- [ ] **Step 7: Commit**

```bash
git add frontend/src/
git commit -m "feat: add layout shell, nav, topbar, index.css, App.tsx"
```

---

## Task 5: Dashboard page

**Files:**
- Create: `frontend/src/pages/Dashboard.tsx`

- [ ] **Step 1: Create `frontend/src/pages/Dashboard.tsx`**

```tsx
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { MetricCard } from '../components/cards/MetricCard'
import { StatusBadge } from '../components/StatusBadge'
import { RiskBadge } from '../components/RiskBadge'
import { useCases } from '../hooks/useCases'
import { usePolling } from '../hooks/usePolling'
import { apiFetch } from '../lib/api'
import type { Metrics, CaseSummary, CaseStatus } from '../types'

function fmt(n: number | null | undefined) {
  if (n == null) return '—'
  return `₹${Number(n).toLocaleString('en-IN')}`
}

function fmtDate(s: string | null) {
  if (!s) return '—'
  return new Date(s).toLocaleString('en-IN', { dateStyle: 'short', timeStyle: 'short' })
}

const STATUS_FILTERS: CaseStatus[] = [
  'BOUNCED', 'FIELD_PENDING', 'REHAB_ALLOCATED', 'NEXT_CYCLE', 'CLOSED'
]

export function Dashboard() {
  const { data: cases, lastUpdated } = useCases()
  const { data: metrics } = usePolling<Metrics>(() => apiFetch('/api/metrics'), 5000)
  const [statusFilter, setStatusFilter] = useState<CaseStatus | 'ALL'>('ALL')
  const navigate = useNavigate()

  const filtered = (cases ?? []).filter(
    c => statusFilter === 'ALL' || c.case_status === statusFilter
  )

  return (
    <Shell lastUpdated={lastUpdated}>
      {/* Metrics bar */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        <MetricCard label="Active Cases" value={metrics?.total ?? '—'} />
        <MetricCard
          label="Bounced"
          value={metrics?.by_status?.BOUNCED ?? 0}
          sub="awaiting resolution"
          accent={(metrics?.by_status?.BOUNCED ?? 0) > 0}
        />
        <MetricCard
          label="High Risk"
          value={metrics?.high_risk ?? '—'}
          accent={(metrics?.high_risk ?? 0) > 0}
        />
        <MetricCard
          label="Closed This Week"
          value={metrics?.closed_this_week ?? '—'}
          sub="resolved"
        />
      </div>

      {/* Case list */}
      <div className="bg-white border border-gray-200 rounded-lg">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
          <h2 className="text-sm font-semibold text-gray-900">Cases</h2>
          <div className="flex gap-2">
            <button
              onClick={() => setStatusFilter('ALL')}
              className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
                statusFilter === 'ALL'
                  ? 'bg-indigo-600 text-white'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}
            >
              All
            </button>
            {STATUS_FILTERS.map(s => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
                  statusFilter === s
                    ? 'bg-indigo-600 text-white'
                    : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                }`}
              >
                {s.replace(/_/g, ' ')}
              </button>
            ))}
          </div>
        </div>

        {/* Table */}
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-100">
              {['Loan ID', 'Customer', 'EMI', 'Status', 'Risk', 'Since Bounce', 'Updated'].map(h => (
                <th key={h} className="px-5 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wide">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 && (
              <tr>
                <td colSpan={7} className="px-5 py-8 text-sm text-gray-400 text-center">
                  No cases
                </td>
              </tr>
            )}
            {filtered.map(c => (
              <tr
                key={c.loan_id}
                onClick={() => navigate(`/cases/${c.loan_id}`)}
                className={`border-b border-gray-50 hover:bg-gray-50 cursor-pointer transition-colors ${
                  c.risk_priority === 'HIGH' ? 'border-l-2 border-l-red-400' : ''
                }`}
              >
                <td className="px-5 py-3 text-sm font-mono text-indigo-600">{c.loan_id}</td>
                <td className="px-5 py-3">
                  <p className="text-sm font-medium text-gray-900">{c.customer_name ?? '—'}</p>
                  <p className="text-xs text-gray-400">{c.customer_phone ?? ''}</p>
                </td>
                <td className="px-5 py-3 text-sm text-gray-700">{fmt(c.emi_amount)}</td>
                <td className="px-5 py-3"><StatusBadge status={c.case_status} /></td>
                <td className="px-5 py-3"><RiskBadge risk={c.risk_priority} /></td>
                <td className="px-5 py-3 text-sm text-gray-600">
                  {c.days_since_bounce != null ? `${c.days_since_bounce}d` : '—'}
                </td>
                <td className="px-5 py-3 text-xs text-gray-400">{fmtDate(c.updated_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Shell>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/pages/Dashboard.tsx
git commit -m "feat: add Dashboard page with metrics bar and case list"
```

---

## Task 6: PhaseTimeline + WorkflowVisualizer components

**Files:**
- Create: `frontend/src/components/PhaseTimeline.tsx`
- Create: `frontend/src/components/WorkflowVisualizer.tsx`

- [ ] **Step 1: Create `frontend/src/components/PhaseTimeline.tsx`**

```tsx
import { Link } from 'react-router-dom'
import type { CaseFull, CaseStatus } from '../types'

interface Phase {
  number: number
  label: string
  statuses: CaseStatus[]
  steps: { label: string; done: (c: CaseFull) => boolean }[]
}

const PHASES: Phase[] = [
  {
    number: 1, label: 'Pre-Due',
    statuses: ['PRE_DUE'],
    steps: [
      { label: 'SMS sent (T-10)', done: c => !!c.created_at },
      { label: 'Voice call (T-5)', done: c => !!c.created_at },
      { label: 'SMS sent (T-1)', done: c => !!c.created_at },
    ],
  },
  {
    number: 2, label: 'Bounce Response',
    statuses: ['BOUNCED', 'REASON_DISCOVERED', 'OCR_CONFIRMED'],
    steps: [
      { label: 'NACH bounced', done: c => !!c.bounce_date },
      { label: 'Voice call — reason found', done: c => !!c.reason_code },
      { label: 'OCR confirmed', done: c => !!c.ocr_confidence },
    ],
  },
  {
    number: 3, label: 'Field Resolution',
    statuses: ['FIELD_PENDING', 'FIELD_DISPATCHED', 'COLLECTED'],
    steps: [
      { label: 'Supervisor approved', done: c => !!c.supervisor_approved_at },
      { label: 'Agent dispatched', done: c => c.field_status === 'DISPATCHED' || !!c.field_receipt_number },
      { label: 'Cash collected', done: c => !!c.field_receipt_number },
    ],
  },
  {
    number: 4, label: 'NACH Rehab',
    statuses: ['REHAB_ALLOCATED', 'NACH_REREGISTERED'],
    steps: [
      { label: 'AI analysis complete', done: c => !!c.ai_resolution_path },
      { label: 'Tele-caller allocated', done: c => !!c.ai_case_summary },
      { label: 'E-mandate submitted', done: c => !!c.new_nach_bank },
    ],
  },
  {
    number: 5, label: 'Next Cycle',
    statuses: ['NEXT_CYCLE', 'CLOSED'],
    steps: [
      { label: 'Reminder sent', done: c => c.case_status === 'NEXT_CYCLE' || c.case_status === 'CLOSED' },
      { label: 'NACH succeeded', done: c => c.case_status === 'CLOSED' },
      { label: 'Case closed', done: c => !!c.case_closed_at },
    ],
  },
]

const STATUS_PHASE: Record<CaseStatus, number> = {
  PRE_DUE: 1, BOUNCED: 2, REASON_DISCOVERED: 2, OCR_CONFIRMED: 2,
  FIELD_PENDING: 3, FIELD_DISPATCHED: 3, COLLECTED: 3,
  REHAB_ALLOCATED: 4, NACH_REREGISTERED: 4,
  NEXT_CYCLE: 5, CLOSED: 5,
}

interface Props {
  caseData: CaseFull
}

export function PhaseTimeline({ caseData }: Props) {
  const activePhase = STATUS_PHASE[caseData.case_status] ?? 1

  return (
    <div className="space-y-3">
      {PHASES.map(phase => {
        const isDone = activePhase > phase.number
        const isActive = activePhase === phase.number

        return (
          <div
            key={phase.number}
            className={`bg-white border rounded-lg p-4 ${
              isActive
                ? 'border-l-2 border-l-indigo-600 border-t-gray-200 border-r-gray-200 border-b-gray-200'
                : 'border-gray-200'
            }`}
          >
            <div className="flex items-center gap-2 mb-2">
              <span className={`text-sm ${isDone ? 'text-green-600' : isActive ? 'text-indigo-600 font-medium' : 'text-gray-400'}`}>
                {isDone ? '✓' : isActive ? '●' : '○'}
              </span>
              <span className={`text-sm font-medium ${isDone ? 'text-gray-700' : isActive ? 'text-gray-900' : 'text-gray-400'}`}>
                Phase {phase.number} · {phase.label}
              </span>
            </div>
            <div className="space-y-1 pl-5">
              {phase.steps.map(step => (
                <p key={step.label} className={`text-xs ${step.done(caseData) ? 'text-gray-600' : 'text-gray-400'}`}>
                  {step.done(caseData) ? '✓' : '›'} {step.label}
                </p>
              ))}
            </div>
          </div>
        )
      })}

      {/* Action buttons */}
      {caseData.case_status === 'FIELD_PENDING' && (
        <Link
          to={`/cases/${caseData.loan_id}/approve`}
          className="block w-full text-center px-4 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-md hover:bg-indigo-700 transition-colors mt-4"
        >
          Approve Dispatch →
        </Link>
      )}
      {caseData.case_status === 'REHAB_ALLOCATED' && (
        <Link
          to={`/cases/${caseData.loan_id}/tele`}
          className="block w-full text-center px-4 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-md hover:bg-indigo-700 transition-colors mt-4"
        >
          Tele Dashboard →
        </Link>
      )}
    </div>
  )
}
```

- [ ] **Step 2: Create `frontend/src/components/WorkflowVisualizer.tsx`**

```tsx
import { useExecution } from '../hooks/useExecution'
import type { ExecutionNode } from '../types'

function NodeCard({ node }: { node: ExecutionNode }) {
  const styles = {
    ok:      'bg-white border-green-300 text-green-600',
    error:   'bg-red-50 border-red-400 text-red-600',
    not_run: 'bg-gray-50 border-gray-200 text-gray-400',
  }
  const icons = { ok: '✓', error: '✗', not_run: '—' }

  return (
    <div className="flex flex-col items-center gap-1">
      <div
        className={`relative w-28 min-h-[64px] border rounded-md px-2 py-2 flex flex-col items-center justify-center text-center group ${styles[node.status]}`}
        title={node.error ?? undefined}
      >
        <p className="text-xs font-medium text-gray-700 leading-tight break-words">{node.name}</p>
        <p className={`text-sm font-bold mt-1 ${styles[node.status].split(' ')[2]}`}>
          {icons[node.status]}
        </p>
        {node.error && (
          <div className="absolute bottom-full mb-1 left-0 right-0 z-10 hidden group-hover:block">
            <div className="bg-gray-900 text-white text-xs rounded p-2 text-left">
              {node.error}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function Arrow() {
  return (
    <div className="flex items-center self-center px-1">
      <div className="w-6 h-px bg-gray-300" />
      <div className="text-gray-300 text-xs">›</div>
    </div>
  )
}

interface Props {
  loanId: string
}

export function WorkflowVisualizer({ loanId }: Props) {
  const { data: execution, error } = useExecution(loanId)

  if (error) {
    return (
      <div className="bg-white border border-gray-200 rounded-lg p-5">
        <p className="text-xs font-medium text-gray-500 uppercase tracking-widest mb-3">Workflow Execution</p>
        <p className="text-xs text-gray-400">Could not load execution data: {error}</p>
      </div>
    )
  }

  if (!execution) {
    return (
      <div className="bg-white border border-gray-200 rounded-lg p-5">
        <p className="text-xs font-medium text-gray-500 uppercase tracking-widest mb-3">Workflow Execution</p>
        <p className="text-xs text-gray-400">Loading...</p>
      </div>
    )
  }

  const ago = execution.started_at
    ? `${Math.round((Date.now() - new Date(execution.started_at).getTime()) / 60000)}m ago`
    : ''

  const statusColor = execution.status === 'success' ? 'text-green-600' : execution.status === 'error' ? 'text-red-600' : 'text-gray-500'

  return (
    <div className="bg-white border border-gray-200 rounded-lg p-5">
      <div className="flex items-center justify-between mb-4">
        <div>
          <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">Workflow Execution</p>
          <p className="text-sm font-medium text-gray-900 mt-0.5">{execution.workflow_name}</p>
        </div>
        <div className="text-right">
          <span className={`text-xs font-medium ${statusColor}`}>{execution.status}</span>
          <p className="text-xs text-gray-400 mt-0.5">
            {ago}{execution.duration_ms ? ` · ${execution.duration_ms}ms` : ''}
          </p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <div className="flex items-start gap-0 min-w-max pb-2">
          {execution.nodes.map((node, i) => (
            <div key={node.name} className="flex items-center">
              <NodeCard node={node} />
              {i < execution.nodes.length - 1 && <Arrow />}
            </div>
          ))}
        </div>
      </div>

      <div className="flex gap-4 mt-3 pt-3 border-t border-gray-100">
        <span className="text-xs text-gray-400 flex items-center gap-1">
          <span className="inline-block w-2 h-2 rounded-sm border border-green-300 bg-white" /> OK
        </span>
        <span className="text-xs text-gray-400 flex items-center gap-1">
          <span className="inline-block w-2 h-2 rounded-sm border border-red-400 bg-red-50" /> Error
        </span>
        <span className="text-xs text-gray-400 flex items-center gap-1">
          <span className="inline-block w-2 h-2 rounded-sm border border-gray-200 bg-gray-50" /> Not run
        </span>
      </div>
    </div>
  )
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/PhaseTimeline.tsx frontend/src/components/WorkflowVisualizer.tsx
git commit -m "feat: add PhaseTimeline and WorkflowVisualizer components"
```

---

## Task 7: Case Detail page

**Files:**
- Create: `frontend/src/pages/CaseDetail.tsx`

- [ ] **Step 1: Create `frontend/src/pages/CaseDetail.tsx`**

```tsx
import { Link, useParams } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { StatusBadge } from '../components/StatusBadge'
import { RiskBadge } from '../components/RiskBadge'
import { ConfidenceBar } from '../components/ConfidenceBar'
import { EvidenceCard } from '../components/cards/EvidenceCard'
import { PhaseTimeline } from '../components/PhaseTimeline'
import { WorkflowVisualizer } from '../components/WorkflowVisualizer'
import { useCase } from '../hooks/useCase'

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <span className="text-xs text-gray-500 shrink-0 w-32">{label}</span>
      <span className="text-sm text-gray-900 text-right">{value ?? '—'}</span>
    </div>
  )
}

function fmt(n: number | null) {
  if (n == null) return '—'
  return `₹${Number(n).toLocaleString('en-IN')}`
}

function fmtTs(s: string | null) {
  if (!s) return null
  return new Date(s).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
}

export function CaseDetail() {
  const { loanId } = useParams<{ loanId: string }>()
  const { data: c, lastUpdated } = useCase(loanId!)

  if (!c) {
    return (
      <Shell>
        <p className="text-sm text-gray-400">Loading...</p>
      </Shell>
    )
  }

  return (
    <Shell lastUpdated={lastUpdated}>
      {/* Breadcrumb + header */}
      <div className="flex items-center gap-3 mb-6">
        <Link to="/" className="text-xs text-gray-400 hover:text-indigo-600">← Cases</Link>
        <span className="text-gray-200">|</span>
        <span className="text-sm font-semibold text-gray-900">{c.customer_name}</span>
        <span className="text-xs font-mono text-gray-400">{c.loan_id}</span>
        <StatusBadge status={c.case_status} />
        <RiskBadge risk={c.risk_priority} />
      </div>

      {/* Two-column layout */}
      <div className="grid grid-cols-[280px_1fr] gap-6 mb-6">
        {/* Left: Phase timeline */}
        <PhaseTimeline caseData={c} />

        {/* Right: Evidence cards */}
        <div className="space-y-4">
          {/* Identity */}
          <EvidenceCard title="Loan">
            <Row label="Customer" value={c.customer_name} />
            <Row label="Phone" value={c.customer_phone} />
            <Row label="EMI Amount" value={fmt(c.emi_amount)} />
            <Row label="Due Date" value={c.emi_due_date} />
          </EvidenceCard>

          {/* Bounce */}
          {c.nach_return_code && (
            <EvidenceCard title="Bounce">
              <Row label="Return Code" value={c.nach_return_code} />
              <Row label="Bounce Date" value={fmtTs(c.bounce_date)} />
              {c.payment_link_url && (
                <Row label="Payment Link" value={
                  <a href={c.payment_link_url} target="_blank" rel="noreferrer"
                    className="text-indigo-600 hover:underline text-sm">
                    Open ↗
                  </a>
                } />
              )}
            </EvidenceCard>
          )}

          {/* Voice call */}
          {c.reason_code && (
            <EvidenceCard title="Voice Call">
              <Row label="Reason Code" value={c.reason_code} />
              <Row label="Confidence" value={c.voice_reason_confidence} />
              {c.voice_call_summary && (
                <div>
                  <p className="text-xs text-gray-500 mb-1">Transcript</p>
                  <p className="text-sm text-gray-700 italic">"{c.voice_call_summary}"</p>
                </div>
              )}
              {c.voice_reason_explanation && (
                <div>
                  <p className="text-xs text-gray-500 mb-1">Analysis</p>
                  <p className="text-sm text-gray-600">{c.voice_reason_explanation}</p>
                </div>
              )}
            </EvidenceCard>
          )}

          {/* OCR */}
          {c.ocr_bank_detected && (
            <EvidenceCard title="OCR Screenshot">
              <Row label="Bank Detected" value={c.ocr_bank_detected} />
              <Row label="Classification" value={c.ocr_classification} />
              {c.ocr_confidence != null && (
                <div>
                  <p className="text-xs text-gray-500 mb-1.5">Confidence</p>
                  <ConfidenceBar value={c.ocr_confidence} />
                </div>
              )}
              {c.ocr_extracted_text && (
                <div>
                  <p className="text-xs text-gray-500 mb-1">Extracted Text</p>
                  <p className="text-xs text-gray-600 font-mono bg-gray-50 rounded p-2 leading-relaxed">
                    {c.ocr_extracted_text.slice(0, 300)}{c.ocr_extracted_text.length > 300 ? '…' : ''}
                  </p>
                </div>
              )}
            </EvidenceCard>
          )}

          {/* Field Resolution */}
          {c.field_agent_name && (
            <EvidenceCard title="Field Resolution">
              <Row label="Agent" value={`${c.field_agent_name} · ${c.field_agent_distance_km ?? '?'} km`} />
              <Row label="Approved By" value={c.supervisor_approved_by} />
              <Row label="Approved At" value={fmtTs(c.supervisor_approved_at)} />
              <Row label="Receipt" value={c.field_receipt_number} />
            </EvidenceCard>
          )}

          {/* AI Analysis */}
          {c.ai_resolution_path && (
            <EvidenceCard title="AI Case Analysis">
              <Row label="Resolution Path" value={
                <span className="px-2 py-0.5 rounded text-xs font-medium bg-violet-100 text-violet-700">
                  {c.ai_resolution_path}
                </span>
              } />
              {c.ai_case_summary && (
                <div>
                  <p className="text-xs text-gray-500 mb-1">Summary</p>
                  <p className="text-sm text-gray-700">{c.ai_case_summary}</p>
                </div>
              )}
            </EvidenceCard>
          )}

          {/* New NACH */}
          {c.new_nach_bank && (
            <EvidenceCard title="New NACH">
              <Row label="Bank" value={c.new_nach_bank} />
              <Row label="Account" value={c.new_nach_account_last4 ? `****${c.new_nach_account_last4}` : null} />
              <Row label="Mandate Type" value={c.new_nach_mandate_type} />
              <Row label="Tele-caller" value={c.tele_caller_name} />
            </EvidenceCard>
          )}

          {/* Closed */}
          {c.case_closed_at && (
            <EvidenceCard title="Case Closed">
              <Row label="Closed At" value={fmtTs(c.case_closed_at)} />
              <Row label="NACH Result" value={c.next_cycle_nach_result} />
            </EvidenceCard>
          )}
        </div>
      </div>

      {/* Workflow Visualizer — full width */}
      <WorkflowVisualizer loanId={loanId!} />
    </Shell>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/pages/CaseDetail.tsx
git commit -m "feat: add Case Detail page with evidence cards and workflow visualizer"
```

---

## Task 8: Supervisor Approval + Tele-caller pages

**Files:**
- Create: `frontend/src/pages/SupervisorApproval.tsx`
- Create: `frontend/src/pages/TeleCaller.tsx`

- [ ] **Step 1: Create `frontend/src/pages/SupervisorApproval.tsx`**

```tsx
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { ConfidenceBar } from '../components/ConfidenceBar'
import { useCase } from '../hooks/useCase'
import { apiFetch } from '../lib/api'

export function SupervisorApproval() {
  const { loanId } = useParams<{ loanId: string }>()
  const { data: c } = useCase(loanId!)
  const [supervisor, setSupervisor] = useState('Vikram')
  const [loading, setLoading] = useState(false)
  const [approved, setApproved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const alreadyApproved = !!c?.supervisor_approved_by

  async function handleApprove() {
    setLoading(true)
    setError(null)
    try {
      await apiFetch(`/api/cases/${loanId}/approve-field`, {
        method: 'POST',
        body: JSON.stringify({ supervisor }),
      })
      setApproved(true)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed')
    } finally {
      setLoading(false)
    }
  }

  if (!c) {
    return <Shell hideNav><p className="text-sm text-gray-400 text-center mt-20">Loading...</p></Shell>
  }

  return (
    <Shell hideNav>
      <div className="max-w-lg mx-auto mt-12">
        <div className="bg-white border border-gray-200 rounded-lg p-8 space-y-6">
          <div>
            <h1 className="text-base font-semibold text-gray-900">Field Dispatch Approval</h1>
            <p className="text-xs text-gray-400 mt-1">{loanId}</p>
          </div>

          {/* Customer */}
          <div className="space-y-2">
            <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">Customer</p>
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-gray-900">{c.customer_name}</span>
              <span className="text-sm text-gray-500">{c.customer_phone}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-gray-600">EMI Amount</span>
              <span className="text-sm font-medium text-gray-900">
                ₹{Number(c.emi_amount).toLocaleString('en-IN')}
              </span>
            </div>
          </div>

          <hr className="border-gray-100" />

          {/* Evidence */}
          <div className="space-y-3">
            <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">Evidence</p>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">Reason Code</span>
              <span className="font-medium text-gray-900">{c.reason_code ?? '—'}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">OCR Classification</span>
              <span className="font-medium text-gray-900">{c.ocr_classification ?? '—'}</span>
            </div>
            {c.ocr_confidence != null && (
              <div>
                <p className="text-sm text-gray-500 mb-1.5">OCR Confidence</p>
                <ConfidenceBar value={c.ocr_confidence} />
              </div>
            )}
            {c.voice_call_summary && (
              <div>
                <p className="text-sm text-gray-500 mb-1">Voice Summary</p>
                <p className="text-sm text-gray-700 italic bg-gray-50 rounded p-3">
                  "{c.voice_call_summary}"
                </p>
              </div>
            )}
          </div>

          <hr className="border-gray-100" />

          {/* Agent */}
          <div className="space-y-2">
            <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">Recommended Agent</p>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">Agent</span>
              <span className="font-medium text-gray-900">
                {c.field_agent_name ?? '—'}
                {c.field_agent_distance_km != null && (
                  <span className="text-gray-400 font-normal"> · {c.field_agent_distance_km} km</span>
                )}
              </span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">Collection</span>
              <span className="font-medium text-gray-900">
                Cash · ₹{Number(c.emi_amount).toLocaleString('en-IN')}
              </span>
            </div>
          </div>

          <hr className="border-gray-100" />

          {/* Action */}
          {alreadyApproved || approved ? (
            <div className="flex items-center gap-2 text-green-600">
              <span className="text-lg">✓</span>
              <span className="text-sm font-medium">
                Approved by {c.supervisor_approved_by ?? supervisor}
                {c.supervisor_approved_at && (
                  <span className="text-gray-400 font-normal">
                    {' '}at {new Date(c.supervisor_approved_at).toLocaleTimeString('en-IN')}
                  </span>
                )}
              </span>
            </div>
          ) : (
            <div className="space-y-3">
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Your name</label>
                <input
                  value={supervisor}
                  onChange={e => setSupervisor(e.target.value)}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
                />
              </div>
              {error && <p className="text-xs text-red-500">{error}</p>}
              <div className="flex gap-3">
                <button
                  onClick={handleApprove}
                  disabled={loading}
                  className="flex-1 px-4 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-md hover:bg-indigo-700 disabled:opacity-50 transition-colors"
                >
                  {loading ? 'Approving…' : '✓ Approve'}
                </button>
                <button className="flex-1 px-4 py-2.5 border border-gray-300 text-gray-600 text-sm font-medium rounded-md hover:bg-gray-50 transition-colors">
                  ✗ Reject
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </Shell>
  )
}
```

- [ ] **Step 2: Create `frontend/src/pages/TeleCaller.tsx`**

```tsx
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { useCase } from '../hooks/useCase'
import { apiFetch } from '../lib/api'

const BANKS = ['ICICI', 'HDFC', 'SBI', 'Axis', 'Kotak', 'Yes Bank', 'PNB', 'Other']
const MANDATE_TYPES = ['E-mandate (net banking)', 'E-mandate (debit card)', 'Physical NACH', 'UPI Autopay']

export function TeleCaller() {
  const { loanId } = useParams<{ loanId: string }>()
  const { data: c } = useCase(loanId!)
  const [form, setForm] = useState({ new_bank: 'ICICI', account_last4: '', mandate_type: MANDATE_TYPES[0], tele_caller_name: 'Anjali' })
  const [loading, setLoading] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const alreadySubmitted = !!c?.new_nach_bank

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!form.account_last4) { setError('Account last 4 digits required'); return }
    setLoading(true)
    setError(null)
    try {
      await apiFetch(`/api/cases/${loanId}/submit-emandate`, {
        method: 'POST',
        body: JSON.stringify(form),
      })
      setSubmitted(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed')
    } finally {
      setLoading(false)
    }
  }

  if (!c) return <Shell hideNav><p className="text-sm text-gray-400 text-center mt-20">Loading...</p></Shell>

  return (
    <Shell hideNav>
      <div className="max-w-lg mx-auto mt-12">
        <div className="bg-white border border-gray-200 rounded-lg p-8 space-y-6">
          <div>
            <h1 className="text-base font-semibold text-gray-900">Tele-caller Dashboard</h1>
            <p className="text-xs text-gray-400 mt-1">{loanId} · {c.customer_name}</p>
          </div>

          {/* AI Brief */}
          {c.ai_case_summary && (
            <div className="bg-gray-50 border border-gray-200 rounded-lg p-4">
              <p className="text-xs font-medium text-gray-500 uppercase tracking-widest mb-2">AI Brief</p>
              <p className="text-sm text-gray-700 leading-relaxed">{c.ai_case_summary}</p>
            </div>
          )}

          <hr className="border-gray-100" />

          {/* Form or submitted state */}
          {alreadySubmitted || submitted ? (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-green-600">
                <span className="text-lg">✓</span>
                <span className="text-sm font-medium">E-mandate submitted successfully</span>
              </div>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-500">Bank</span>
                  <span className="font-medium text-gray-900">{c.new_nach_bank}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Account</span>
                  <span className="font-medium text-gray-900">****{c.new_nach_account_last4}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Mandate Type</span>
                  <span className="font-medium text-gray-900">{c.new_nach_mandate_type}</span>
                </div>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">E-Mandate Submission</p>

              <div>
                <label className="text-xs text-gray-500 mb-1 block">New Bank</label>
                <select
                  value={form.new_bank}
                  onChange={e => setForm(f => ({ ...f, new_bank: e.target.value }))}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
                >
                  {BANKS.map(b => <option key={b}>{b}</option>)}
                </select>
              </div>

              <div>
                <label className="text-xs text-gray-500 mb-1 block">Account Last 4 Digits</label>
                <input
                  value={form.account_last4}
                  onChange={e => setForm(f => ({ ...f, account_last4: e.target.value.replace(/\D/g, '').slice(0, 4) }))}
                  placeholder="4721"
                  maxLength={4}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
                />
              </div>

              <div>
                <label className="text-xs text-gray-500 mb-1 block">Mandate Type</label>
                <select
                  value={form.mandate_type}
                  onChange={e => setForm(f => ({ ...f, mandate_type: e.target.value }))}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
                >
                  {MANDATE_TYPES.map(t => <option key={t}>{t}</option>)}
                </select>
              </div>

              <div>
                <label className="text-xs text-gray-500 mb-1 block">Your Name</label>
                <input
                  value={form.tele_caller_name}
                  onChange={e => setForm(f => ({ ...f, tele_caller_name: e.target.value }))}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
                />
              </div>

              {error && <p className="text-xs text-red-500">{error}</p>}

              <button
                type="submit"
                disabled={loading}
                className="w-full px-4 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-md hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                {loading ? 'Submitting…' : 'Submit E-Mandate'}
              </button>
            </form>
          )}
        </div>
      </div>
    </Shell>
  )
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/SupervisorApproval.tsx frontend/src/pages/TeleCaller.tsx
git commit -m "feat: add Supervisor Approval and Tele-caller pages"
```

---

## Task 9: Approvals Queue + Activity Feed + Executions pages

**Files:**
- Create: `frontend/src/pages/Approvals.tsx`
- Create: `frontend/src/pages/Activity.tsx`
- Create: `frontend/src/pages/Executions.tsx`

- [ ] **Step 1: Create `frontend/src/pages/Approvals.tsx`**

```tsx
import { Link } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { useCases } from '../hooks/useCases'

export function Approvals() {
  const { data: cases, lastUpdated } = useCases()

  const fieldPending = (cases ?? []).filter(c => c.case_status === 'FIELD_PENDING')
  const rehabAllocated = (cases ?? []).filter(c => c.case_status === 'REHAB_ALLOCATED')

  function Section({ title, items, actionLabel, actionHref }: {
    title: string
    items: typeof fieldPending
    actionLabel: string
    actionHref: (id: string) => string
  }) {
    return (
      <div className="bg-white border border-gray-200 rounded-lg">
        <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-gray-900">{title}</h2>
          <span className="text-xs text-gray-400">{items.length} pending</span>
        </div>
        {items.length === 0 ? (
          <p className="px-5 py-6 text-sm text-gray-400">No pending items</p>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-100">
                {['Loan ID', 'Customer', 'EMI', 'Agent', ''].map(h => (
                  <th key={h} className="px-5 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map(c => (
                <tr key={c.loan_id} className="border-b border-gray-50 hover:bg-gray-50">
                  <td className="px-5 py-3 text-sm font-mono text-indigo-600">{c.loan_id}</td>
                  <td className="px-5 py-3 text-sm text-gray-900">{c.customer_name}</td>
                  <td className="px-5 py-3 text-sm text-gray-600">₹{Number(c.emi_amount).toLocaleString('en-IN')}</td>
                  <td className="px-5 py-3 text-sm text-gray-600">—</td>
                  <td className="px-5 py-3 text-right">
                    <Link
                      to={actionHref(c.loan_id)}
                      className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
                    >
                      {actionLabel} →
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    )
  }

  return (
    <Shell lastUpdated={lastUpdated}>
      <h1 className="text-base font-semibold text-gray-900 mb-6">Pending Actions</h1>
      <div className="space-y-6">
        <Section
          title="Awaiting Field Approval"
          items={fieldPending}
          actionLabel="Review"
          actionHref={id => `/cases/${id}/approve`}
        />
        <Section
          title="Awaiting E-Mandate"
          items={rehabAllocated}
          actionLabel="Tele Dashboard"
          actionHref={id => `/cases/${id}/tele`}
        />
      </div>
    </Shell>
  )
}
```

- [ ] **Step 2: Create `frontend/src/pages/Activity.tsx`**

```tsx
import { Link } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { usePolling } from '../hooks/usePolling'
import { apiFetch } from '../lib/api'
import type { ActivityEvent } from '../types'

function groupByDate(events: ActivityEvent[]) {
  const groups: Record<string, ActivityEvent[]> = {}
  for (const e of events) {
    const d = new Date(e.timestamp)
    const today = new Date()
    const yesterday = new Date(today)
    yesterday.setDate(today.getDate() - 1)

    let label: string
    if (d.toDateString() === today.toDateString()) label = 'Today'
    else if (d.toDateString() === yesterday.toDateString()) label = 'Yesterday'
    else label = d.toLocaleDateString('en-IN', { dateStyle: 'medium' })

    if (!groups[label]) groups[label] = []
    groups[label].push(e)
  }
  return groups
}

export function Activity() {
  const { data: events, lastUpdated } = usePolling<ActivityEvent[]>(
    () => apiFetch('/api/activity'),
    10000
  )

  const grouped = groupByDate(events ?? [])

  return (
    <Shell lastUpdated={lastUpdated}>
      <h1 className="text-base font-semibold text-gray-900 mb-6">Activity</h1>
      <div className="bg-white border border-gray-200 rounded-lg">
        {Object.keys(grouped).length === 0 && (
          <p className="px-5 py-8 text-sm text-gray-400 text-center">No activity yet</p>
        )}
        {Object.entries(grouped).map(([date, evts]) => (
          <div key={date}>
            <div className="px-5 py-2 bg-gray-50 border-b border-gray-100">
              <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">{date}</p>
            </div>
            {evts.map((e, i) => (
              <div key={i} className="flex items-center gap-4 px-5 py-3 border-b border-gray-50 hover:bg-gray-50">
                <span className="text-xs text-gray-400 font-mono w-12 shrink-0">
                  {new Date(e.timestamp).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                </span>
                <Link
                  to={`/cases/${e.loan_id}`}
                  className="text-xs font-mono text-indigo-600 hover:text-indigo-800 shrink-0"
                >
                  {e.loan_id}
                </Link>
                <span className="text-sm text-gray-700">{e.event}</span>
              </div>
            ))}
          </div>
        ))}
      </div>
    </Shell>
  )
}
```

- [ ] **Step 3: Create `frontend/src/pages/Executions.tsx`**

```tsx
import { useState } from 'react'
import { Shell } from '../components/layout/Shell'
import { usePolling } from '../hooks/usePolling'
import { apiFetch } from '../lib/api'
import type { ExecutionSummary, Execution } from '../types'

function NodeRow({ name, status, error }: { name: string; status: string; error: string | null }) {
  const icon = status === 'ok' ? '✓' : status === 'error' ? '✗' : '—'
  const color = status === 'ok' ? 'text-green-600' : status === 'error' ? 'text-red-600' : 'text-gray-400'
  return (
    <div className="flex items-start gap-3 py-1.5 border-b border-gray-50 last:border-0">
      <span className={`text-xs font-medium w-4 shrink-0 ${color}`}>{icon}</span>
      <span className="text-xs text-gray-700">{name}</span>
      {error && <span className="text-xs text-red-500 ml-auto">{error.slice(0, 80)}</span>}
    </div>
  )
}

export function Executions() {
  const { data: executions, lastUpdated } = usePolling<ExecutionSummary[]>(
    () => apiFetch('/api/executions'),
    5000
  )
  const [expanded, setExpanded] = useState<number | null>(null)
  const [detail, setDetail] = useState<Record<number, Execution>>({})

  async function toggle(id: number) {
    if (expanded === id) { setExpanded(null); return }
    setExpanded(id)
    if (!detail[id]) {
      const data = await apiFetch<Execution>(`/api/executions/${id}`)
      setDetail(d => ({ ...d, [id]: data }))
    }
  }

  return (
    <Shell lastUpdated={lastUpdated}>
      <h1 className="text-base font-semibold text-gray-900 mb-6">Workflow Executions</h1>
      <div className="bg-white border border-gray-200 rounded-lg">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-100">
              {['#', 'Workflow', 'Status', 'Started', 'Duration', ''].map(h => (
                <th key={h} className="px-5 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wide">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(executions ?? []).map(e => {
              const isError = e.status === 'error'
              const isExpanded = expanded === e.id
              const dur = e.started_at && e.stopped_at
                ? `${Math.round((new Date(e.stopped_at).getTime() - new Date(e.started_at).getTime()) / 100) / 10}s`
                : '—'
              return (
                <>
                  <tr
                    key={e.id}
                    onClick={() => toggle(e.id)}
                    className={`border-b border-gray-50 cursor-pointer transition-colors ${isError ? 'bg-red-50 hover:bg-red-100' : 'hover:bg-gray-50'}`}
                  >
                    <td className="px-5 py-3 text-xs text-gray-400 font-mono">{e.id}</td>
                    <td className="px-5 py-3 text-sm text-gray-900">{e.workflow_name}</td>
                    <td className="px-5 py-3">
                      <span className={`text-xs font-medium ${isError ? 'text-red-600' : 'text-green-600'}`}>
                        {isError ? '✗ error' : '✓ success'}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-xs text-gray-500">
                      {e.started_at ? new Date(e.started_at).toLocaleString('en-IN', { dateStyle: 'short', timeStyle: 'short' }) : '—'}
                    </td>
                    <td className="px-5 py-3 text-xs text-gray-500">{dur}</td>
                    <td className="px-5 py-3 text-xs text-indigo-600">{isExpanded ? '▲' : '▼'}</td>
                  </tr>
                  {isExpanded && detail[e.id] && (
                    <tr key={`${e.id}-detail`} className="bg-gray-50 border-b border-gray-100">
                      <td colSpan={6} className="px-8 py-4">
                        <div className="space-y-0">
                          {detail[e.id].nodes.map(n => (
                            <NodeRow key={n.name} name={n.name} status={n.status} error={n.error} />
                          ))}
                        </div>
                      </td>
                    </tr>
                  )}
                </>
              )
            })}
          </tbody>
        </table>
      </div>
    </Shell>
  )
}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Approvals.tsx frontend/src/pages/Activity.tsx frontend/src/pages/Executions.tsx
git commit -m "feat: add Approvals, Activity, and Executions pages"
```

---

## Task 10: Start frontend and verify all pages

- [ ] **Step 1: Start the full stack**

```bash
# Git Bash
docker compose up -d
```

Wait ~30 seconds for the frontend to finish npm install on first run.

- [ ] **Step 2: Open the dashboard**

Open `http://localhost:5173` in a browser.

Expected: Dashboard page loads with metrics bar and case table.

- [ ] **Step 3: Verify each route**

| URL | Expected |
|---|---|
| `http://localhost:5173/` | Metrics bar + case list table |
| `http://localhost:5173/cases/LOAN-PK-2024-001` | 2-column layout with evidence cards + workflow visualizer |
| `http://localhost:5173/cases/LOAN-PK-2024-001/approve` | Standalone approval card, no nav |
| `http://localhost:5173/cases/LOAN-PK-2024-001/tele` | AI brief + e-mandate form, no nav |
| `http://localhost:5173/approvals` | Two sections: Field Pending + Rehab Allocated |
| `http://localhost:5173/activity` | Events grouped by date |
| `http://localhost:5173/executions` | Execution list, clickable rows expand node detail |

- [ ] **Step 4: Verify hot reload works**

Edit any text string in `frontend/src/components/layout/TopBar.tsx` (e.g. change "Collections" to "Collections v1"). Save. Browser should update in <1 second without a page refresh.

- [ ] **Step 5: Final commit**

```bash
git add .
git commit -m "feat: collections dashboard frontend complete — all 7 pages verified"
```

---

## Self-Review

**Spec coverage check:**

| Spec requirement | Task |
|---|---|
| Dashboard with metrics bar (4 cards) | Task 5 |
| Case list with status/risk filter | Task 5 |
| Case Detail 2-column layout | Task 7 |
| PhaseTimeline — 5 phases, active highlighted | Task 6 |
| Evidence cards per phase | Task 7 |
| WorkflowVisualizer — node level, ok/error/not_run | Task 6 |
| Supervisor Approval standalone page | Task 8 |
| Tele-caller Dashboard standalone page | Task 8 |
| Approvals Queue | Task 9 |
| Activity Feed grouped by date | Task 9 |
| Executions page with inline expansion | Task 9 |
| StatusBadge with per-status colours | Task 3 |
| RiskBadge HIGH/NORMAL | Task 3 |
| ConfidenceBar 4px height | Task 3 |
| Helvetica Neue font globally | Task 4 (index.css) |
| No shadcn, pure Tailwind | All tasks |
| Card pattern throughout | All tasks |
| No shadows — border only | All tasks |
| Polling 5s / 10s | Task 2 (hooks) |
| Hot reload via volume mounts | Plan 1 Task 3 |
| React Router v6 routes | Task 4 (App.tsx) |

All spec requirements covered. ✓
