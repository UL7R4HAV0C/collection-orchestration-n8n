interface Props {
  lastUpdated: Date | null
}

export function TopBar({ lastUpdated }: Props) {
  const ago = lastUpdated
    ? `${Math.floor((Date.now() - lastUpdated.getTime()) / 1000)}s ago`
    : '—'

  return (
    <header className="h-[52px] bg-white border-b border-gray-200 flex items-center justify-between px-6 shrink-0">
      <span className="text-sm font-semibold text-gray-900">
        Collections
      </span>
      <span className="text-xs text-gray-400">Updated {ago}</span>
    </header>
  )
}
