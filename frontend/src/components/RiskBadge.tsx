interface Props {
  risk: string | null
}

export function RiskBadge({ risk }: Props) {
  if (risk === 'HIGH') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded border border-red-200 text-[10px] font-bold uppercase tracking-wide bg-red-50 text-red-600">
        <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-pulse" />
        HIGH
      </span>
    )
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded border border-slate-200 text-[10px] font-semibold uppercase tracking-wide bg-slate-50 text-slate-400">
      NORMAL
    </span>
  )
}
