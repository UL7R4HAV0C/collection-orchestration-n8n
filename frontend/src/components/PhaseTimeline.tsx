import { Link } from 'react-router-dom'
import type { CaseFull, CaseStatus } from '../types'

interface Phase {
  number: number
  label: string
  statuses: CaseStatus[]
  steps: { label: string; done: (c: CaseFull) => boolean }[]
}

const PHASES: Phase[] = [
  {
    number: 1, label: 'Pre-Due',
    statuses: ['PRE_DUE'],
    steps: [
      { label: 'SMS sent (T-10)', done: c => !!c.created_at },
      { label: 'Voice call (T-5)', done: c => !!c.created_at },
      { label: 'SMS sent (T-1)', done: c => !!c.created_at },
    ],
  },
  {
    number: 2, label: 'Bounce Response',
    statuses: ['BOUNCED', 'REASON_DISCOVERED', 'OCR_CONFIRMED'],
    steps: [
      { label: 'NACH bounced', done: c => !!c.bounce_date },
      { label: 'Voice call — reason found', done: c => !!c.reason_code },
      { label: 'OCR confirmed', done: c => !!c.ocr_confidence },
    ],
  },
  {
    number: 3, label: 'Field Resolution',
    statuses: ['FIELD_PENDING', 'FIELD_DISPATCHED', 'COLLECTED'],
    steps: [
      { label: 'Supervisor approved', done: c => !!c.supervisor_approved_at },
      { label: 'Agent dispatched', done: c => c.field_status === 'DISPATCHED' || !!c.field_receipt_number },
      { label: 'Cash collected', done: c => !!c.field_receipt_number },
    ],
  },
  {
    number: 4, label: 'NACH Rehab',
    statuses: ['REHAB_ALLOCATED', 'NACH_REREGISTERED'],
    steps: [
      { label: 'AI analysis complete', done: c => !!c.ai_resolution_path },
      { label: 'Tele-caller allocated', done: c => !!c.ai_case_summary },
      { label: 'E-mandate submitted', done: c => !!c.new_nach_bank },
    ],
  },
  {
    number: 5, label: 'Next Cycle',
    statuses: ['NEXT_CYCLE', 'CLOSED'],
    steps: [
      { label: 'Reminder sent', done: c => c.case_status === 'NEXT_CYCLE' || c.case_status === 'CLOSED' },
      { label: 'NACH succeeded', done: c => c.case_status === 'CLOSED' },
      { label: 'Case closed', done: c => !!c.case_closed_at },
    ],
  },
]

const STATUS_PHASE: Record<CaseStatus, number> = {
  PRE_DUE: 1, BOUNCED: 2, REASON_DISCOVERED: 2, OCR_CONFIRMED: 2,
  FIELD_PENDING: 3, FIELD_DISPATCHED: 3, COLLECTED: 3,
  REHAB_ALLOCATED: 4, NACH_REREGISTERED: 4,
  NEXT_CYCLE: 5, CLOSED: 5,
}

interface Props {
  caseData: CaseFull
}

export function PhaseTimeline({ caseData }: Props) {
  const activePhase = STATUS_PHASE[caseData.case_status] ?? 1

  return (
    <div className="space-y-3">
      {PHASES.map(phase => {
        const isDone = activePhase > phase.number
        const isActive = activePhase === phase.number

        return (
          <div
            key={phase.number}
            className={`bg-white border rounded-lg p-4 ${
              isActive
                ? 'border-l-2 border-l-indigo-600 border-t-gray-200 border-r-gray-200 border-b-gray-200'
                : 'border-gray-200'
            }`}
          >
            <div className="flex items-center gap-2 mb-2">
              <span className={`text-sm ${isDone ? 'text-green-600' : isActive ? 'text-indigo-600 font-medium' : 'text-gray-400'}`}>
                {isDone ? '✓' : isActive ? '●' : '○'}
              </span>
              <span className={`text-sm font-medium ${isDone ? 'text-gray-700' : isActive ? 'text-gray-900' : 'text-gray-400'}`}>
                Phase {phase.number} · {phase.label}
              </span>
            </div>
            <div className="space-y-1 pl-5">
              {phase.steps.map(step => (
                <p key={step.label} className={`text-xs ${step.done(caseData) ? 'text-gray-600' : 'text-gray-400'}`}>
                  {step.done(caseData) ? '✓' : '›'} {step.label}
                </p>
              ))}
            </div>
          </div>
        )
      })}

      {caseData.case_status === 'FIELD_PENDING' && (
        <Link
          to={`/cases/${caseData.loan_id}/approve`}
          className="block w-full text-center px-4 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-md hover:bg-indigo-700 transition-colors mt-4"
        >
          Approve Dispatch →
        </Link>
      )}
      {caseData.case_status === 'REHAB_ALLOCATED' && (
        <Link
          to={`/cases/${caseData.loan_id}/tele`}
          className="block w-full text-center px-4 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-md hover:bg-indigo-700 transition-colors mt-4"
        >
          Tele Dashboard →
        </Link>
      )}
    </div>
  )
}
