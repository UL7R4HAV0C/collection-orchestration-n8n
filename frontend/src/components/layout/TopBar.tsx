import { useState, useEffect } from 'react'

interface Props {
  lastUpdated: Date | null
}

export function TopBar({ lastUpdated }: Props) {
  const [, tick] = useState(0)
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
    : '—'

  return (
    <header className="h-[48px] bg-white shrink-0 flex items-center justify-between px-6"
            style={{ borderBottom: '1px solid #e2e8f0' }}>
      <div className="flex items-center gap-6">
        <span className="text-xs font-medium text-gray-400 tracking-widest uppercase">Dashboard</span>
      </div>
      <div className="flex items-center gap-3">
        <span className="flex items-center gap-1.5 text-xs text-gray-400">
          <span className="w-1.5 h-1.5 rounded-full bg-green-400" />
          Live · {ago}
        </span>
      </div>
    </header>
  )
}
