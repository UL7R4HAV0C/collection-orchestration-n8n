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
      <h1 className="text-base font-semibold text-gray-900 mb-6">Activity</h1>
      <div className="bg-white border border-gray-200 rounded-lg">
        {Object.keys(grouped).length === 0 && (
          <p className="px-5 py-8 text-sm text-gray-400 text-center">No activity yet</p>
        )}
        {Object.entries(grouped).map(([date, evts]) => (
          <div key={date}>
            <div className="px-5 py-2 bg-gray-50 border-b border-gray-100">
              <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">{date}</p>
            </div>
            {evts.map((e, i) => (
              <div key={i} className="flex items-center gap-4 px-5 py-3 border-b border-gray-50 hover:bg-gray-50">
                <span className="text-xs text-gray-400 font-mono w-12 shrink-0">
                  {new Date(e.timestamp).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                </span>
                <Link to={`/cases/${e.loan_id}`} className="text-xs font-mono text-indigo-600 hover:text-indigo-800 shrink-0">
                  {e.loan_id}
                </Link>
                <span className="text-sm text-gray-700">{e.event}</span>
              </div>
            ))}
          </div>
        ))}
      </div>
    </Shell>
  )
}
