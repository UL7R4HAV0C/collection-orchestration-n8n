import { useExecution } from '../hooks/useExecution'
import type { ExecutionNode } from '../types'

const NODE_BG: Record<string, string> = {
  ok:      'bg-white border-green-300',
  error:   'bg-red-50 border-red-400',
  not_run: 'bg-slate-50 border-slate-200',
}
const NODE_ICON: Record<string, string> = { ok: '✓', error: '✗', not_run: '—' }
const NODE_ICON_COLOR: Record<string, string> = {
  ok:      'text-green-600',
  error:   'text-red-500',
  not_run: 'text-slate-300',
}

function NodeCard({ node, index }: { node: ExecutionNode; index: number }) {
  const delay = `${index * 40}ms`
  return (
    <div className="flex flex-col items-center">
      <div
        className={`node-in relative w-28 min-h-[70px] border rounded-lg px-2 py-2.5 flex flex-col items-center justify-center text-center group cursor-default ${NODE_BG[node.status]}`}
        style={{ animationDelay: delay }}
        title={node.error ?? undefined}
      >
        {/* status top-right dot */}
        <span className={`absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full ${
          node.status === 'ok' ? 'bg-green-400' :
          node.status === 'error' ? 'bg-red-500' :
          'bg-slate-300'
        }`} />

        <p className="text-[10px] font-medium text-slate-700 leading-tight break-words text-center px-1">{node.name}</p>
        <p className={`text-base font-bold mt-1.5 ${NODE_ICON_COLOR[node.status]}`}>
          {NODE_ICON[node.status]}
        </p>

        {/* Error tooltip */}
        {node.error && (
          <div className="absolute bottom-full mb-2 left-1/2 -translate-x-1/2 z-20 hidden group-hover:block w-52 pointer-events-none">
            <div className="bg-slate-900 text-white text-[10px] rounded-lg p-2.5 text-left shadow-xl leading-relaxed">
              {node.error}
            </div>
            <div className="w-2 h-2 bg-slate-900 rotate-45 mx-auto -mt-1" />
          </div>
        )}
      </div>
    </div>
  )
}

function Connector({ index }: { index: number }) {
  const delay = `${index * 40 + 20}ms`
  return (
    <div className="flex items-center self-center node-in" style={{ animationDelay: delay }}>
      <div className="w-5 h-px bg-slate-300" />
      <div className="w-0 h-0"
           style={{ borderTop: '4px solid transparent', borderBottom: '4px solid transparent', borderLeft: '5px solid #cbd5e1' }} />
    </div>
  )
}

interface Props { loanId: string }

export function WorkflowVisualizer({ loanId }: Props) {
  const { data: execution, error } = useExecution(loanId)

  if (error) {
    return (
      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <p className="text-[10px] font-semibold text-slate-400 uppercase tracking-widest mb-2">Last Execution</p>
        <p className="text-xs text-slate-400">Could not load: {error}</p>
      </div>
    )
  }

  if (!execution) {
    return (
      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <p className="text-[10px] font-semibold text-slate-400 uppercase tracking-widest mb-3">Last Execution</p>
        <div className="flex gap-3">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="w-28 h-[70px] rounded-lg shimmer" />
          ))}
        </div>
      </div>
    )
  }

  const ago = execution.started_at
    ? (() => {
        const s = Math.round((Date.now() - new Date(execution.started_at).getTime()) / 1000)
        if (s < 60) return `${s}s ago`
        if (s < 3600) return `${Math.floor(s/60)}m ago`
        return `${Math.floor(s/3600)}h ago`
      })()
    : ''

  const isSuccess = execution.status === 'success'
  const isError = execution.status === 'error'
  const okCount = execution.nodes.filter(n => n.status === 'ok').length
  const errCount = execution.nodes.filter(n => n.status === 'error').length
  const skipCount = execution.nodes.filter(n => n.status === 'not_run').length

  return (
    <div className="bg-white border border-slate-200 rounded-lg p-5">
      {/* Header */}
      <div className="flex items-start justify-between mb-5">
        <div>
          <p className="text-[10px] font-semibold text-slate-400 uppercase tracking-widest mb-1">Last Execution</p>
          <p className="text-sm font-semibold text-slate-900">{execution.workflow_name}</p>
        </div>
        <div className="flex items-center gap-3 text-right">
          <div className="flex gap-2">
            <span className="text-[10px] text-green-600 font-medium">{okCount} ok</span>
            {errCount > 0 && <span className="text-[10px] text-red-500 font-medium">{errCount} err</span>}
            {skipCount > 0 && <span className="text-[10px] text-slate-400">{skipCount} skip</span>}
          </div>
          <div className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${
            isSuccess ? 'bg-green-50 text-green-700' :
            isError ? 'bg-red-50 text-red-600' :
            'bg-slate-100 text-slate-500'
          }`}>
            <span>{isSuccess ? '✓' : isError ? '✗' : '○'}</span>
            <span>{execution.status}</span>
          </div>
          <p className="text-[10px] text-slate-400 tabular-nums">
            {ago}{execution.duration_ms ? ` · ${execution.duration_ms}ms` : ''}
          </p>
        </div>
      </div>

      {/* Node graph */}
      <div className="overflow-x-auto pb-2">
        <div className="flex items-center min-w-max gap-0">
          {execution.nodes.map((node, i) => (
            <div key={`${node.name}-${i}`} className="flex items-center">
              <NodeCard node={node} index={i} />
              {i < execution.nodes.length - 1 && <Connector index={i} />}
            </div>
          ))}
        </div>
      </div>

      {/* Legend */}
      <div className="flex gap-4 mt-4 pt-3 border-t border-slate-100">
        {[
          { color: 'bg-green-400', label: 'OK' },
          { color: 'bg-red-500', label: 'Error' },
          { color: 'bg-slate-300', label: 'Not run' },
        ].map(({ color, label }) => (
          <span key={label} className="flex items-center gap-1.5 text-[10px] text-slate-400">
            <span className={`w-1.5 h-1.5 rounded-full ${color}`} />
            {label}
          </span>
        ))}
      </div>
    </div>
  )
}
