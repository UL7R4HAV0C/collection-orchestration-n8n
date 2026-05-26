import { useState } from 'react'
import { Shell } from '../components/layout/Shell'
import { usePolling } from '../hooks/usePolling'
import { apiFetch } from '../lib/api'
import type { ExecutionSummary, Execution } from '../types'

function NodeRow({ name, status, error }: { name: string; status: string; error: string | null }) {
  const icon = status === 'ok' ? '✓' : status === 'error' ? '✗' : '—'
  const color = status === 'ok' ? 'text-green-500' : status === 'error' ? 'text-red-500' : 'text-slate-300'
  return (
    <div className="flex items-center gap-3 py-1.5 border-b border-slate-50 last:border-0">
      <span className={`text-xs font-bold w-4 shrink-0 ${color}`}>{icon}</span>
      <span className="text-xs text-slate-600 flex-1">{name}</span>
      {error && (
        <span className="text-[10px] text-red-400 bg-red-50 px-2 py-0.5 rounded font-mono max-w-[240px] truncate">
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
        <h1 className="text-sm font-semibold text-slate-900">Workflow Executions</h1>
        {executions && (
          <span className="text-[10px] text-slate-400 bg-white border border-slate-200 px-2.5 py-1 rounded-full font-medium">
            {executions.length} recent
          </span>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded-lg fade-up">
        <table className="w-full">
          <thead>
            <tr style={{ borderBottom: '1px solid #f1f5f9' }}>
              {['#', 'Workflow', 'Status', 'Started', 'Dur', ''].map(h => (
                <th key={h} className="px-5 py-3 text-left text-[10px] font-semibold text-slate-400 uppercase tracking-widest">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {!executions && (
              [...Array(5)].map((_, i) => (
                <tr key={i} className="border-b border-slate-50">
                  {[...Array(6)].map((_, j) => (
                    <td key={j} className="px-5 py-3.5">
                      <div className="h-3 rounded shimmer" style={{ width: `${60 + j * 10}%` }} />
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
                    className={`border-b border-slate-50 cursor-pointer tr-hover fade-up ${isError ? 'bg-red-50/60 hover:bg-red-50' : 'hover:bg-slate-50/80'}`}
                    style={{ animationDelay: `${i * 20}ms` }}
                  >
                    <td className="px-5 py-3 text-[10px] text-slate-300 font-mono tabular-nums">{e.id}</td>
                    <td className="px-5 py-3">
                      <span className="text-sm font-medium text-slate-800">{e.workflow_name}</span>
                    </td>
                    <td className="px-5 py-3">
                      <span className={`inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide px-2 py-0.5 rounded-full ${
                        isError
                          ? 'bg-red-100 text-red-600'
                          : 'bg-green-100 text-green-700'
                      }`}>
                        <span>{isError ? '✗' : '✓'}</span>
                        {isError ? 'error' : 'success'}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-[11px] text-slate-400 tabular-nums">{timeAgo}</td>
                    <td className="px-5 py-3 text-[11px] text-slate-400 tabular-nums font-mono">{dur}</td>
                    <td className="px-5 py-3 text-[10px] text-slate-300 text-right select-none">
                      {isExpanded ? '▲' : '▼'}
                    </td>
                  </tr>
                  {isExpanded && (
                    <tr key={`${e.id}-detail`} className="border-b border-slate-100">
                      <td colSpan={6} className="px-6 py-3 bg-slate-50">
                        {detail[e.id] ? (
                          <div>
                            {detail[e.id].nodes.map(n => (
                              <NodeRow key={n.name} name={n.name} status={n.status} error={n.error} />
                            ))}
                          </div>
                        ) : (
                          <div className="flex items-center gap-2 py-2">
                            <div className="w-3 h-3 rounded-full border-2 border-indigo-400 border-t-transparent animate-spin" />
                            <span className="text-xs text-slate-400">Loading nodes...</span>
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
