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

      <div className="bg-white border border-gray-200 rounded-lg">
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
