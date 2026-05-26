import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { MetricCard } from '../components/cards/MetricCard'
import { StatusBadge } from '../components/StatusBadge'
import { RiskBadge } from '../components/RiskBadge'
import { useCases } from '../hooks/useCases'
import { usePolling } from '../hooks/usePolling'
import { apiFetch } from '../lib/api'
import type { Metrics, CaseStatus } from '../types'

function fmt(n: number | null | undefined) {
  if (n == null) return '—'
  return `₹${Number(n).toLocaleString('en-IN')}`
}

function fmtDate(s: string | null) {
  if (!s) return '—'
  const d = new Date(s)
  const now = new Date()
  const diffH = Math.floor((now.getTime() - d.getTime()) / 3600000)
  if (diffH < 1) return `${Math.floor((now.getTime() - d.getTime()) / 60000)}m ago`
  if (diffH < 24) return `${diffH}h ago`
  return d.toLocaleDateString('en-IN', { dateStyle: 'short' })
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
      {/* Metrics row */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="stagger-1">
          <MetricCard label="Total Cases" value={metrics?.total ?? '—'} />
        </div>
        <div className="stagger-2">
          <MetricCard
            label="Bounced"
            value={metrics?.by_status?.BOUNCED ?? 0}
            sub="awaiting resolution"
            accent={(metrics?.by_status?.BOUNCED ?? 0) > 0}
          />
        </div>
        <div className="stagger-3">
          <MetricCard
            label="High Risk"
            value={metrics?.high_risk ?? '—'}
            accent={(metrics?.high_risk ?? 0) > 0}
          />
        </div>
        <div className="stagger-4">
          <MetricCard
            label="Closed This Week"
            value={metrics?.closed_this_week ?? '—'}
            sub="successfully resolved"
          />
        </div>
      </div>

      {/* Case table */}
      <div className="bg-white border border-slate-200 rounded-lg fade-up" style={{ animationDelay: '120ms' }}>
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-slate-100">
          <div className="flex items-center gap-3">
            <h2 className="text-sm font-semibold text-slate-900">Cases</h2>
            {cases && (
              <span className="text-[10px] font-medium text-slate-400 bg-slate-100 px-2 py-0.5 rounded-full">
                {filtered.length}
              </span>
            )}
          </div>
          {/* Filter pills */}
          <div className="flex gap-1.5">
            {(['ALL', ...STATUS_FILTERS] as const).map(s => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`px-2.5 py-1 rounded-md text-[10px] font-semibold uppercase tracking-wide transition-all duration-150 ${
                  statusFilter === s
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-500 hover:text-slate-800 hover:bg-slate-100'
                }`}
              >
                {s === 'ALL' ? 'All' : s.replace(/_/g, ' ')}
              </button>
            ))}
          </div>
        </div>

        {/* Table */}
        <table className="w-full">
          <thead>
            <tr style={{ borderBottom: '1px solid #f1f5f9' }}>
              {['Loan ID', 'Customer', 'EMI', 'Status', 'Risk', 'Since Bounce', 'Updated'].map(h => (
                <th key={h} className="px-5 py-3 text-left text-[10px] font-semibold text-slate-400 uppercase tracking-widest">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 && (
              <tr>
                <td colSpan={7} className="px-5 py-12 text-sm text-slate-400 text-center">
                  <span className="block text-2xl mb-2">◎</span>
                  No cases match this filter
                </td>
              </tr>
            )}
            {filtered.map((c, i) => (
              <tr
                key={c.loan_id}
                onClick={() => navigate(`/cases/${c.loan_id}`)}
                className="tr-hover border-b border-slate-50 hover:bg-indigo-50/40 cursor-pointer group fade-up"
                style={{ animationDelay: `${i * 30 + 150}ms` }}
              >
                {/* HIGH risk indicator as first cell left border trick via box-shadow */}
                <td className="px-5 py-3.5" style={c.risk_priority === 'HIGH' ? { boxShadow: 'inset 3px 0 0 #f87171' } : {}}>
                  <span className="text-xs font-mono font-semibold text-indigo-600 group-hover:text-indigo-700 transition-colors">
                    {c.loan_id}
                  </span>
                </td>
                <td className="px-5 py-3.5">
                  <p className="text-sm font-medium text-slate-900">{c.customer_name ?? '—'}</p>
                  <p className="text-[11px] text-slate-400 mt-0.5">{c.customer_phone ?? ''}</p>
                </td>
                <td className="px-5 py-3.5 text-sm font-medium text-slate-700 tabular-nums">{fmt(c.emi_amount)}</td>
                <td className="px-5 py-3.5"><StatusBadge status={c.case_status} /></td>
                <td className="px-5 py-3.5"><RiskBadge risk={c.risk_priority} /></td>
                <td className="px-5 py-3.5 text-sm text-slate-600 tabular-nums">
                  {c.days_since_bounce != null ? (
                    <span className={c.days_since_bounce > 5 ? 'text-red-500 font-medium' : ''}>
                      {c.days_since_bounce}d
                    </span>
                  ) : '—'}
                </td>
                <td className="px-5 py-3.5 text-[11px] text-slate-400 tabular-nums">{fmtDate(c.updated_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Shell>
  )
}
