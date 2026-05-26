import { useState } from 'react'
import { Chip, Spinner } from '@heroui/react'
import { Shell } from '../components/layout/Shell'
import { usePolling } from '../hooks/usePolling'
import { apiFetch } from '../lib/api'
import type { ExecutionSummary, Execution } from '../types'

function NodeRow({ name, status, error }: { name: string; status: string; error: string | null }) {
  return (
    <div className="flex items-center gap-3 py-1.5 border-b border-border last:border-0">
      <Chip
        size="sm"
        variant="soft"
        color={status === 'ok' ? 'success' : status === 'error' ? 'danger' : 'default'}
      >
        {status === 'ok' ? '✓' : status === 'error' ? '✗' : '—'}
      </Chip>
      <span className="text-xs text-foreground flex-1">{name}</span>
      {error && (
        <span className="text-[10px] text-danger bg-danger-soft px-2 py-0.5 rounded font-mono max-w-[240px] truncate">
          {error}
        </span>
      )}
    </div>
  )
}

export function Executions() {
  const { data: executions, lastUpdated } = usePolling<ExecutionSummary[]>(() => apiFetch('/api/executions'), 5000)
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
      <div className="flex items-center justify-between mb-5">
        <h1 className="text-sm font-semibold text-foreground">Workflow Executions</h1>
        {executions && (
          <Chip size="sm" variant="soft" color="default">{executions.length} recent</Chip>
        )}
      </div>

      <div className="bg-surface rounded-xl border border-border overflow-hidden fade-up" style={{ boxShadow: 'var(--shadow-surface)' }}>
        <table className="w-full">
          <thead>
            <tr className="border-b border-border bg-background">
              {['#', 'Workflow', 'Status', 'Started', 'Duration', ''].map(h => (
                <th key={h} className="px-5 py-3 text-left text-[10px] font-semibold text-muted uppercase tracking-widest">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {!executions && (
              [...Array(5)].map((_, i) => (
                <tr key={i} className="border-b border-border">
                  {[...Array(6)].map((_, j) => (
                    <td key={j} className="px-5 py-3.5">
                      <div className="h-3 rounded shimmer" style={{ width: `${50 + j * 8}%` }} />
                    </td>
                  ))}
                </tr>
              ))
            )}
            {(executions ?? []).map((e, i) => {
              const isError = e.status === 'error'
              const isExpanded = expanded === e.id
              const dur = e.started_at && e.stopped_at
                ? `${Math.round((new Date(e.stopped_at).getTime() - new Date(e.started_at).getTime()) / 100) / 10}s`
                : '—'
              const timeAgo = e.started_at ? (() => {
                const s = Math.round((Date.now() - new Date(e.started_at).getTime()) / 1000)
                if (s < 60) return `${s}s ago`
                if (s < 3600) return `${Math.floor(s/60)}m ago`
                return `${Math.floor(s/3600)}h ago`
              })() : '—'

              return (
                <>
                  <tr
                    key={e.id}
                    onClick={() => toggle(e.id)}
                    className={`tr-hover border-b border-border cursor-pointer fade-up ${isError ? 'bg-danger-soft/30' : 'hover:bg-background'}`}
                    style={{ animationDelay: `${i * 20}ms` }}
                  >
                    <td className="px-5 py-3 text-[10px] text-muted font-mono tabular-nums">{e.id}</td>
                    <td className="px-5 py-3">
                      <span className="text-sm font-medium text-foreground">{e.workflow_name}</span>
                    </td>
                    <td className="px-5 py-3">
                      <Chip size="sm" variant="soft" color={isError ? 'danger' : 'success'}>
                        {isError ? '✗ error' : '✓ success'}
                      </Chip>
                    </td>
                    <td className="px-5 py-3 text-[11px] text-muted tabular-nums">{timeAgo}</td>
                    <td className="px-5 py-3 text-[11px] text-muted tabular-nums font-mono">{dur}</td>
                    <td className="px-5 py-3 text-[10px] text-muted text-right select-none">
                      {isExpanded ? '▲' : '▼'}
                    </td>
                  </tr>
                  {isExpanded && (
                    <tr key={`${e.id}-detail`} className="border-b border-border">
                      <td colSpan={6} className="px-6 py-3 bg-background">
                        {detail[e.id] ? (
                          detail[e.id].nodes.map(n => (
                            <NodeRow key={n.name} name={n.name} status={n.status} error={n.error} />
                          ))
                        ) : (
                          <div className="flex items-center gap-2 py-2">
                            <Spinner size="sm" color="accent" />
                            <span className="text-xs text-muted">Loading nodes…</span>
                          </div>
                        )}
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
