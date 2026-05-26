import { Card } from '@heroui/react'

interface Props {
  label: string
  value: number | string
  sub?: string
  accent?: boolean
  trend?: 'up' | 'down' | 'neutral'
  accentColor?: string
}

export function MetricCard({ label, value, sub, accent, trend, accentColor = '#6366f1' }: Props) {
  return (
    <Card className="card-lift fade-up cursor-default">
      <Card.Content className="p-5">
        <div className="h-[3px] w-8 rounded-full mb-4" style={{ background: accent ? '#ef4444' : accentColor }} />
        <div className="flex items-start justify-between mb-1">
          <p className="text-[10px] font-semibold text-muted uppercase tracking-widest leading-tight">{label}</p>
          {trend && (
            <span className={`text-xs font-medium ${
              trend === 'up' ? 'text-success' : trend === 'down' ? 'text-danger' : 'text-muted'
            }`}>
              {trend === 'up' ? '↑' : trend === 'down' ? '↓' : '→'}
            </span>
          )}
        </div>
        <p className={`text-3xl font-bold leading-none mt-2 ${accent ? 'text-danger' : 'text-foreground'}`}>
          {value}
        </p>
        {sub && <p className="text-[11px] text-muted mt-1.5">{sub}</p>}
      </Card.Content>
    </Card>
  )
}
