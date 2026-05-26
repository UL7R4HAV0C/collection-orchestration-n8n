interface Props {
  label: string
  value: number | string
  sub?: string
  accent?: boolean
  trend?: 'up' | 'down' | 'neutral'
}

export function MetricCard({ label, value, sub, accent, trend }: Props) {
  return (
    <div className={`bg-white rounded-lg p-5 card-lift fade-up cursor-default ${
      accent
        ? 'border border-red-200'
        : 'border border-slate-200'
    }`}>
      <div className="flex items-start justify-between mb-3">
        <p className="text-[10px] font-semibold text-slate-400 uppercase tracking-widest leading-tight">{label}</p>
        {trend && (
          <span className={`text-xs ${trend === 'up' ? 'text-green-500' : trend === 'down' ? 'text-red-500' : 'text-slate-400'}`}>
            {trend === 'up' ? '↑' : trend === 'down' ? '↓' : '→'}
          </span>
        )}
      </div>
      <p className={`text-3xl font-semibold leading-none mb-1.5 ${accent ? 'text-red-600' : 'text-slate-900'}`}>
        {value}
      </p>
      {sub && (
        <p className="text-[11px] text-slate-400">{sub}</p>
      )}
    </div>
  )
}
