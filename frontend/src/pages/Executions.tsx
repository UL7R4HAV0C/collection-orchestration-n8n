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
                  <tr key={e.id} onClick={() => toggle(e.id)}
                    className={`border-b border-gray-50 cursor-pointer transition-colors ${isError ? 'bg-red-50 hover:bg-red-100' : 'hover:bg-gray-50'}`}>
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
