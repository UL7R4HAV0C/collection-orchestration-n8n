import { Chip } from '@heroui/react'

interface Props { risk: string | null }

export function RiskBadge({ risk }: Props) {
  if (risk === 'HIGH') {
    return (
      <Chip color="danger" variant="soft" size="sm"
        startContent={<span className="w-1.5 h-1.5 rounded-full bg-current opacity-70 animate-pulse ml-1" />}>
        HIGH
      </Chip>
    )
  }
  return (
    <Chip color="default" variant="soft" size="sm">
      Normal
    </Chip>
  )
}
