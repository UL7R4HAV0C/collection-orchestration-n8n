import { useState, useEffect } from 'react'
import { useLocation } from 'react-router-dom'

const PAGE_LABELS: Record<string, string> = {
  '/':           'Cases',
  '/approvals':  'Pending Actions',
  '/activity':   'Activity Feed',
  '/executions': 'Workflow Executions',
}

interface Props { lastUpdated: Date | null }

export function TopBar({ lastUpdated }: Props) {
  const [, tick] = useState(0)
  const location = useLocation()

  useEffect(() => {
    const id = setInterval(() => tick(n => n + 1), 5000)
    return () => clearInterval(id)
  }, [])

  const ago = lastUpdated
    ? (() => {
        const s = Math.floor((Date.now() - lastUpdated.getTime()) / 1000)
        if (s < 5) return 'just now'
        if (s < 60) return `${s}s ago`
        return `${Math.floor(s / 60)}m ago`
      })()
    : null

  const pageLabel = Object.entries(PAGE_LABELS).find(([path]) =>
    path === '/' ? location.pathname === '/' : location.pathname.startsWith(path)
  )?.[1] ?? 'Dashboard'

  return (
    <header className="h-[48px] bg-surface border-b border-border shrink-0 flex items-center justify-between px-6">
      <span className="text-[11px] font-semibold text-muted tracking-[0.1em] uppercase">
        {pageLabel}
      </span>
      <div className="flex items-center gap-4">
        {ago && <span className="text-[11px] text-muted">Updated {ago}</span>}
        <div className="flex items-center gap-1.5">
          <span className="relative flex h-1.5 w-1.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-60" />
            <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-green-500" />
          </span>
          <span className="text-[11px] text-green-600 font-medium">Live</span>
        </div>
      </div>
    </header>
  )
}
