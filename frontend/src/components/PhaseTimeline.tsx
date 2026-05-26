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
    <div className="space-y-2">
      {PHASES.map((phase, idx) => {
        const isDone = activePhase > phase.number
        const isActive = activePhase === phase.number
        const isFuture = activePhase < phase.number

        return (
          <div
            key={phase.number}
            className={`rounded-lg p-3.5 fade-up transition-all duration-200 ${
              isActive
                ? 'bg-white border-2 border-indigo-500 shadow-sm shadow-indigo-100'
                : isDone
                ? 'bg-white border border-slate-200'
                : 'bg-slate-50 border border-slate-150'
            }`}
            style={{ animationDelay: `${idx * 50}ms` }}
          >
            <div className="flex items-center gap-2.5 mb-2">
              {/* Phase indicator */}
              <div className={`w-5 h-5 rounded-full flex items-center justify-center shrink-0 text-[10px] font-bold ${
                isDone ? 'bg-green-500 text-white' :
                isActive ? 'bg-indigo-600 text-white' :
                'bg-slate-200 text-slate-400'
              }`}>
                {isDone ? '✓' : phase.number}
              </div>
              <div className="flex-1 min-w-0">
                <p className={`text-xs font-semibold ${
                  isActive ? 'text-indigo-700' : isDone ? 'text-slate-700' : 'text-slate-400'
                }`}>
                  {phase.label}
                </p>
              </div>
              {isActive && (
                <span className="text-[9px] font-bold uppercase tracking-widest text-indigo-500 bg-indigo-50 px-1.5 py-0.5 rounded">
                  Active
                </span>
              )}
            </div>

            {/* Steps */}
            {!isFuture && (
              <div className="space-y-1 pl-7">
                {phase.steps.map(step => (
                  <div key={step.label} className="flex items-center gap-1.5">
                    <span className={`text-[10px] ${step.done(caseData) ? 'text-green-500' : 'text-slate-300'}`}>
                      {step.done(caseData) ? '✓' : '·'}
                    </span>
                    <p className={`text-[11px] ${step.done(caseData) ? 'text-slate-600' : 'text-slate-400'}`}>
                      {step.label}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )
      })}

      {/* Action buttons */}
      {caseData.case_status === 'FIELD_PENDING' && (
        <Link
          to={`/cases/${caseData.loan_id}/approve`}
          className="block w-full text-center px-4 py-2.5 bg-indigo-600 text-white text-sm font-semibold rounded-lg hover:bg-indigo-700 transition-colors mt-3 shadow-sm shadow-indigo-200"
        >
          Approve Dispatch →
        </Link>
      )}
      {caseData.case_status === 'REHAB_ALLOCATED' && (
        <Link
          to={`/cases/${caseData.loan_id}/tele`}
          className="block w-full text-center px-4 py-2.5 bg-violet-600 text-white text-sm font-semibold rounded-lg hover:bg-violet-700 transition-colors mt-3 shadow-sm shadow-violet-200"
        >
          Tele Dashboard →
        </Link>
      )}
    </div>
  )
}
