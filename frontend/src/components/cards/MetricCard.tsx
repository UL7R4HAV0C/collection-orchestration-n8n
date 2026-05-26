interface Props {
  label: string
  value: number | string
  sub?: string
  accent?: boolean
}

export function MetricCard({ label, value, sub, accent }: Props) {
  return (
    <div className={`bg-white border rounded-lg p-5 ${accent ? 'border-red-200' : 'border-gray-200'}`}>
      <p className="text-xs font-medium text-gray-500 uppercase tracking-widest mb-2">{label}</p>
      <p className={`text-2xl font-semibold ${accent ? 'text-red-600' : 'text-gray-900'}`}>{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-1">{sub}</p>}
    </div>
  )
}
