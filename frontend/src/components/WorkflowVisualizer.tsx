import { Chip, Spinner } from '@heroui/react'
import { useExecution } from '../hooks/useExecution'
import type { ExecutionNode } from '../types'

function NodeCard({ node, index }: { node: ExecutionNode; index: number }) {
  const color =
    node.status === 'ok' ? { bg: 'bg-success-soft', dot: 'bg-success', border: 'border-success/30' } :
    node.status === 'error' ? { bg: 'bg-danger-soft', dot: 'bg-danger', border: 'border-danger/30' } :
    { bg: 'bg-background', dot: 'bg-border', border: 'border-border' }

  return (
    <div className="flex flex-col items-center">
      <div
        className={`node-in relative w-28 min-h-[68px] border rounded-xl px-2 py-2.5 flex flex-col items-center justify-center text-center group cursor-default ${color.bg} ${color.border}`}
        style={{ animationDelay: `${index * 40}ms` }}
        title={node.error ?? undefined}
      >
        <span className={`absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full ${color.dot}`} />
        <p className="text-[10px] font-medium text-foreground leading-tight break-words px-1">{node.name}</p>
        <p className={`text-sm font-bold mt-1 ${
          node.status === 'ok' ? 'text-success' :
          node.status === 'error' ? 'text-danger' : 'text-muted'
        }`}>
          {node.status === 'ok' ? '✓' : node.status === 'error' ? '✗' : '—'}
        </p>
        {node.error && (
          <div className="absolute bottom-full mb-2 left-1/2 -translate-x-1/2 z-20 hidden group-hover:block w-52 pointer-events-none">
            <div className="bg-foreground text-surface text-[10px] rounded-lg p-2.5 text-left shadow-overlay leading-relaxed">
              {node.error}
            </div>
            <div className="w-2 h-2 bg-foreground rotate-45 mx-auto -mt-1" />
          </div>
        )}
      </div>
    </div>
  )
}

function Connector({ index }: { index: number }) {
  return (
    <div className="flex items-center self-center node-in" style={{ animationDelay: `${index * 40 + 20}ms` }}>
      <div className="w-5 h-px bg-border" />
      <div className="w-0 h-0"
           style={{ borderTop: '4px solid transparent', borderBottom: '4px solid transparent', borderLeft: '5px solid var(--border)' }} />
    </div>
  )
}

interface Props { loanId: string }

export function WorkflowVisualizer({ loanId }: Props) {
  const { data: execution, error } = useExecution(loanId)

  if (error) return (
    <div className="bg-surface rounded-xl border border-border p-5" style={{ boxShadow: 'var(--shadow-surface)' }}>
      <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-2">Last Execution</p>
      <p className="text-xs text-muted">Could not load: {error}</p>
    </div>
  )

  if (!execution) return (
    <div className="bg-surface rounded-xl border border-border p-5" style={{ boxShadow: 'var(--shadow-surface)' }}>
      <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-3">Last Execution</p>
      <div className="flex gap-3">
        {[...Array(5)].map((_, i) => <div key={i} className="w-28 h-[68px] rounded-xl shimmer" />)}
      </div>
    </div>
  )

  const ago = execution.started_at ? (() => {
    const s = Math.round((Date.now() - new Date(execution.started_at).getTime()) / 1000)
    if (s < 60) return `${s}s ago`
    if (s < 3600) return `${Math.floor(s/60)}m ago`
    return `${Math.floor(s/3600)}h ago`
  })() : ''

  const okCount = execution.nodes.filter(n => n.status === 'ok').length
  const errCount = execution.nodes.filter(n => n.status === 'error').length
  const skipCount = execution.nodes.filter(n => n.status === 'not_run').length

  return (
    <div className="bg-surface rounded-xl border border-border p-5" style={{ boxShadow: 'var(--shadow-surface)' }}>
      <div className="flex items-start justify-between mb-5">
        <div>
          <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-1">Last Execution</p>
          <p className="text-sm font-semibold text-foreground">{execution.workflow_name}</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex gap-1.5">
            {okCount > 0 && <Chip size="sm" variant="soft" color="success">{okCount} ok</Chip>}
            {errCount > 0 && <Chip size="sm" variant="soft" color="danger">{errCount} err</Chip>}
            {skipCount > 0 && <Chip size="sm" variant="soft" color="default">{skipCount} skip</Chip>}
          </div>
          <Chip size="sm" variant="soft" color={execution.status === 'success' ? 'success' : execution.status === 'error' ? 'danger' : 'default'}>
            {execution.status === 'success' ? '✓' : '✗'} {execution.status}
          </Chip>
          <span className="text-[10px] text-muted tabular-nums">
            {ago}{execution.duration_ms ? ` · ${execution.duration_ms}ms` : ''}
          </span>
        </div>
      </div>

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

      <div className="flex gap-4 mt-4 pt-3 border-t border-border">
        {[
          { color: 'bg-success', label: 'OK' },
          { color: 'bg-danger', label: 'Error' },
          { color: 'bg-border', label: 'Not run' },
        ].map(({ color, label }) => (
          <span key={label} className="flex items-center gap-1.5 text-[10px] text-muted">
            <span className={`w-1.5 h-1.5 rounded-full ${color}`} />
            {label}
          </span>
        ))}
      </div>
    </div>
  )
}
