interface Props {
  value: number  // 0–1
  label?: string
}

export function ConfidenceBar({ value, label }: Props) {
  const pct = Math.round(value * 100)
  const color = pct >= 80 ? 'bg-green-500' : pct >= 60 ? 'bg-amber-400' : 'bg-red-400'
  const textColor = pct >= 80 ? 'text-green-700' : pct >= 60 ? 'text-amber-700' : 'text-red-600'

  return (
    <div className="flex items-center gap-3">
      <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full bar-fill ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className={`text-xs font-semibold w-8 text-right tabular-nums ${textColor}`}>{pct}%</span>
      {label && <span className="text-xs text-slate-400">{label}</span>}
    </div>
  )
}
