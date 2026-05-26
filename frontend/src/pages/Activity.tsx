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
  const { data: events, lastUpdated } = usePolling<ActivityEvent[]>(() => apiFetch('/api/activity'), 10000)
  const grouped = groupByDate(events ?? [])

  return (
    <Shell lastUpdated={lastUpdated}>
      <div className="bg-surface rounded-xl border border-border overflow-hidden fade-up" style={{ boxShadow: 'var(--shadow-surface)' }}>
        {Object.keys(grouped).length === 0 && (
          <p className="px-5 py-10 text-sm text-muted text-center">No activity yet</p>
        )}
        {Object.entries(grouped).map(([date, evts]) => (
          <div key={date}>
            <div className="px-5 py-2.5 bg-background border-b border-border">
              <p className="text-[10px] font-semibold text-muted uppercase tracking-widest">{date}</p>
            </div>
            {evts.map((e, i) => (
              <div
                key={i}
                className="flex items-center gap-4 px-5 py-3 border-b border-border hover:bg-background transition-colors slide-left"
                style={{ animationDelay: `${i * 20}ms` }}
              >
                <span className="text-[11px] text-muted font-mono w-12 shrink-0 tabular-nums">
                  {new Date(e.timestamp).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                </span>
                <Link to={`/cases/${e.loan_id}`} className="text-xs font-mono text-accent hover:underline shrink-0">
                  {e.loan_id}
                </Link>
                <span className="text-sm text-foreground">{e.event}</span>
              </div>
            ))}
          </div>
        ))}
      </div>
    </Shell>
  )
}
