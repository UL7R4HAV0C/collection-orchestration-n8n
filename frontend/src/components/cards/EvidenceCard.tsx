interface Props {
  title: string
  children: React.ReactNode
  accent?: string  // optional left-border color class e.g. 'border-l-green-400'
}

export function EvidenceCard({ title, children, accent }: Props) {
  return (
    <div className={`bg-white border border-slate-200 rounded-lg p-5 fade-up ${accent ? `border-l-2 ${accent}` : ''}`}>
      <p className="text-[10px] font-semibold text-slate-400 uppercase tracking-widest mb-3">{title}</p>
      <div className="space-y-2.5">{children}</div>
    </div>
  )
}
