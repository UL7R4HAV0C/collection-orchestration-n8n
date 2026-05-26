import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Chip, Spinner, Button } from '@heroui/react'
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
  const diffH = Math.floor((Date.now() - d.getTime()) / 3600000)
  if (diffH < 1) return `${Math.floor((Date.now() - d.getTime()) / 60000)}m ago`
  if (diffH < 24) return `${diffH}h ago`
  return d.toLocaleDateString('en-IN', { dateStyle: 'short' })
}

const STATUS_FILTERS: CaseStatus[] = ['BOUNCED', 'FIELD_PENDING', 'REHAB_ALLOCATED', 'NEXT_CYCLE', 'CLOSED']

export function Dashboard() {
  const { data: cases, lastUpdated } = useCases()
  const { data: metrics } = usePolling<Metrics>(() => apiFetch('/api/metrics'), 5000)
  const [statusFilter, setStatusFilter] = useState<CaseStatus | 'ALL'>('ALL')
  const [triggering, setTriggering] = useState<string | null>(null)
  const navigate = useNavigate()

  async function handleTriggerBounce(loanId: string) {
    setTriggering(loanId)
    try {
      await apiFetch(`/api/cases/${loanId}/trigger-bounce`, {
        method: 'POST',
        body: JSON.stringify({ return_code: 'INSUFFICIENT_FUNDS' }),
      })
    } catch {
      // workflow will update case status async
    } finally {
      setTriggering(null)
    }
  }

  const filtered = (cases ?? []).filter(c => statusFilter === 'ALL' || c.case_status === statusFilter)

  return (
    <Shell lastUpdated={lastUpdated}>
      {/* Metric cards */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="stagger-1">
          <MetricCard label="Total Cases" value={metrics?.total ?? '—'} accentColor="#6366f1" />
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
            accentColor="#ef4444"
          />
        </div>
        <div className="stagger-4">
          <MetricCard
            label="Closed This Week"
            value={metrics?.closed_this_week ?? '—'}
            sub="resolved"
            accentColor="#10b981"
          />
        </div>
      </div>

      {/* Cases table */}
      <div className="bg-surface rounded-xl border border-border overflow-hidden fade-up" style={{ animationDelay: '120ms', boxShadow: 'var(--shadow-surface)' }}>
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-border">
          <div className="flex items-center gap-2.5">
            <h2 className="text-sm font-semibold text-foreground">Cases</h2>
            {cases && (
              <Chip size="sm" variant="soft" color="default">{filtered.length}</Chip>
            )}
          </div>
          <div className="flex gap-1.5">
            {(['ALL', ...STATUS_FILTERS] as const).map(s => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`px-2.5 py-1 rounded-md text-[10px] font-semibold uppercase tracking-wide transition-all duration-150 ${
                  statusFilter === s
                    ? 'bg-accent text-accent-foreground'
                    : 'text-muted hover:text-foreground hover:bg-default'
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
            <tr className="border-b border-border bg-background">
              {['Loan ID', 'Customer', 'EMI', 'Status', 'Risk', 'Since Bounce', 'Updated', ''].map(h => (
                <th key={h} className="px-5 py-3 text-left text-[10px] font-semibold text-muted uppercase tracking-widest">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {!cases && (
              <tr>
                <td colSpan={8} className="px-5 py-12 text-center">
                  <Spinner color="accent" />
                </td>
              </tr>
            )}
            {cases && filtered.length === 0 && (
              <tr>
                <td colSpan={8} className="px-5 py-12 text-sm text-muted text-center">
                  No cases match this filter
                </td>
              </tr>
            )}
            {(filtered).map((c, i) => (
              <tr
                key={c.loan_id}
                onClick={() => navigate(`/cases/${c.loan_id}`)}
                className="tr-hover border-b border-border hover:bg-background cursor-pointer group fade-up"
                style={{ animationDelay: `${i * 25 + 80}ms` }}
              >
                <td className="px-5 py-3.5" style={c.risk_priority === 'HIGH' ? { boxShadow: 'inset 3px 0 0 #ef4444' } : {}}>
                  <span className="text-xs font-mono font-semibold text-accent group-hover:underline">
                    {c.loan_id}
                  </span>
                </td>
                <td className="px-5 py-3.5">
                  <p className="text-sm font-medium text-foreground">{c.customer_name ?? '—'}</p>
                  <p className="text-[11px] text-muted mt-0.5">{c.customer_phone ?? ''}</p>
                </td>
                <td className="px-5 py-3.5 text-sm font-medium text-foreground tabular-nums">{fmt(c.emi_amount)}</td>
                <td className="px-5 py-3.5"><StatusBadge status={c.case_status} /></td>
                <td className="px-5 py-3.5"><RiskBadge risk={c.risk_priority} /></td>
                <td className="px-5 py-3.5 text-sm tabular-nums">
                  {c.days_since_bounce != null ? (
                    <span className={c.days_since_bounce > 5 ? 'text-danger font-medium' : 'text-foreground'}>
                      {c.days_since_bounce}d
                    </span>
                  ) : '—'}
                </td>
                <td className="px-5 py-3.5 text-[11px] text-muted tabular-nums">{fmtDate(c.updated_at)}</td>
                <td className="px-5 py-3.5" onClick={e => e.stopPropagation()}>
                  {c.case_status === 'PRE_DUE' && (
                    <Button
                      variant="secondary"
                      size="sm"
                      isLoading={triggering === c.loan_id}
                      onPress={() => handleTriggerBounce(c.loan_id)}
                    >
                      Simulate Bounce
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Shell>
  )
}
