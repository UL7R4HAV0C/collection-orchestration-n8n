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
