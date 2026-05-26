import type { CaseStatus } from '../types'

const styles: Record<CaseStatus, string> = {
  PRE_DUE:           'bg-slate-100 text-slate-600 border-slate-200',
  BOUNCED:           'bg-red-50 text-red-700 border-red-200',
  REASON_DISCOVERED: 'bg-amber-50 text-amber-700 border-amber-200',
  OCR_CONFIRMED:     'bg-yellow-50 text-yellow-700 border-yellow-200',
  FIELD_PENDING:     'bg-blue-50 text-blue-700 border-blue-200',
  FIELD_DISPATCHED:  'bg-blue-50 text-blue-800 border-blue-300',
  COLLECTED:         'bg-teal-50 text-teal-700 border-teal-200',
  REHAB_ALLOCATED:   'bg-violet-50 text-violet-700 border-violet-200',
  NACH_REREGISTERED: 'bg-violet-50 text-violet-800 border-violet-300',
  NEXT_CYCLE:        'bg-green-50 text-green-700 border-green-200',
  CLOSED:            'bg-green-100 text-green-800 border-green-300',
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
  NACH_REREGISTERED: 'NACH Re-reg.',
  NEXT_CYCLE:        'Next Cycle',
  CLOSED:            'Closed',
}

// States that get a pulsing dot indicator
const urgentStates: CaseStatus[] = ['BOUNCED', 'FIELD_PENDING', 'REHAB_ALLOCATED']
const dotColors: Partial<Record<CaseStatus, string>> = {
  BOUNCED:         'bg-red-500',
  FIELD_PENDING:   'bg-blue-500',
  REHAB_ALLOCATED: 'bg-violet-500',
}

interface Props {
  status: CaseStatus
}

export function StatusBadge({ status }: Props) {
  const isUrgent = urgentStates.includes(status)
  return (
    <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded border text-xs font-medium ${styles[status] ?? 'bg-gray-100 text-gray-600 border-gray-200'} ${isUrgent ? 'badge-urgent' : ''}`}>
      {isUrgent && (
        <span className={`w-1.5 h-1.5 rounded-full ${dotColors[status]} animate-pulse`} />
      )}
      {labels[status] ?? status}
    </span>
  )
}
