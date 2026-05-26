import { Card } from '@heroui/react'

interface Props {
  title: string
  children: React.ReactNode
  accentColor?: string
}

export function EvidenceCard({ title, children, accentColor }: Props) {
  return (
    <Card
      className="fade-up"
      style={accentColor ? { borderLeft: `3px solid ${accentColor}` } : undefined}
    >
      <Card.Content className="p-5">
        <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-3">{title}</p>
        <div className="space-y-2.5">{children}</div>
      </Card.Content>
    </Card>
  )
}
