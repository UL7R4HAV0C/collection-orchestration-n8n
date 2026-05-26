interface Props {
  value: number
  label?: string
}

export function ConfidenceBar({ value, label }: Props) {
  const pct = Math.round(value * 100)
  const color = pct >= 80 ? '#10b981' : pct >= 60 ? '#f59e0b' : '#ef4444'
  const textColor = pct >= 80 ? 'text-emerald-600' : pct >= 60 ? 'text-amber-600' : 'text-red-500'

  return (
    <div className="flex items-center gap-3">
      <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
        <div
          className="h-full rounded-full bar-fill"
          style={{ width: `${pct}%`, background: color }}
        />
      </div>
      <span className={`text-xs font-semibold w-8 text-right tabular-nums ${textColor}`}>{pct}%</span>
      {label && <span className="text-xs text-slate-400">{label}</span>}
    </div>
  )
}
