import { Chip } from '@heroui/react'
import type { CaseStatus } from '../types'

const config: Record<CaseStatus, { color: 'default' | 'success' | 'warning' | 'danger' | 'accent'; label: string; urgent?: boolean }> = {
  PRE_DUE:           { color: 'default',  label: 'Pre-Due' },
  BOUNCED:           { color: 'danger',   label: 'Bounced',        urgent: true },
  REASON_DISCOVERED: { color: 'warning',  label: 'Reason Found' },
  OCR_CONFIRMED:     { color: 'warning',  label: 'OCR Confirmed' },
  FIELD_PENDING:     { color: 'accent',   label: 'Field Pending',  urgent: true },
  FIELD_DISPATCHED:  { color: 'accent',   label: 'Dispatched' },
  COLLECTED:         { color: 'success',  label: 'Collected' },
  REHAB_ALLOCATED:   { color: 'accent',   label: 'Rehab',          urgent: true },
  NACH_REREGISTERED: { color: 'accent',   label: 'NACH Re-reg.' },
  NEXT_CYCLE:        { color: 'success',  label: 'Next Cycle' },
  CLOSED:            { color: 'success',  label: 'Closed' },
}

interface Props { status: CaseStatus }

export function StatusBadge({ status }: Props) {
  const { color, label, urgent } = config[status] ?? { color: 'default', label: status }
  return (
    <Chip
      color={color}
      variant="soft"
      size="sm"
      className={urgent ? 'badge-urgent' : ''}
      startContent={urgent ? (
        <span className="w-1.5 h-1.5 rounded-full bg-current opacity-70 animate-pulse ml-1" />
      ) : undefined}
    >
      {label}
    </Chip>
  )
}
