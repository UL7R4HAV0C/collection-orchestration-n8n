import type { CaseStatus } from '../types'

const styles: Record<CaseStatus, string> = {
  PRE_DUE:           'bg-gray-100 text-gray-600',
  BOUNCED:           'bg-red-100 text-red-600',
  REASON_DISCOVERED: 'bg-amber-100 text-amber-700',
  OCR_CONFIRMED:     'bg-yellow-100 text-yellow-700',
  FIELD_PENDING:     'bg-blue-100 text-blue-700',
  FIELD_DISPATCHED:  'bg-blue-100 text-blue-800',
  COLLECTED:         'bg-teal-100 text-teal-700',
  REHAB_ALLOCATED:   'bg-violet-100 text-violet-700',
  NACH_REREGISTERED: 'bg-violet-100 text-violet-800',
  NEXT_CYCLE:        'bg-green-100 text-green-700',
  CLOSED:            'bg-green-200 text-green-800',
}

const labels: Record<CaseStatus, string> = {
  PRE_DUE:           'Pre-Due',
  BOUNCED:           'Bounced',
  REASON_DISCOVERED: 'Reason Found',
  OCR_CONFIRMED:     'OCR Confirmed',
  FIELD_PENDING:     'Field Pending',
  FIELD_DISPATCHED:  'Dispatched',
  COLLECTED:         'Collected',
  REHAB_ALLOCATED:   'Rehab Allocated',
  NACH_REREGISTERED: 'NACH Re-registered',
  NEXT_CYCLE:        'Next Cycle',
  CLOSED:            'Closed',
}

interface Props {
  status: CaseStatus
}

export function StatusBadge({ status }: Props) {
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${styles[status] ?? 'bg-gray-100 text-gray-600'}`}>
      {labels[status] ?? status}
    </span>
  )
}
