import { Link } from 'react-router-dom'
import { buttonVariants } from '@heroui/styles'
import type { CaseFull, CaseStatus } from '../types'

interface Phase {
  number: number
  label: string
  statuses: CaseStatus[]
  steps: { label: string; done: (c: CaseFull) => boolean }[]
}

const PHASES: Phase[] = [
  {
    number: 1, label: 'Pre-Due', statuses: ['PRE_DUE'],
    steps: [
      { label: 'SMS sent (T-10)', done: c => !!c.created_at },
      { label: 'Voice call (T-5)', done: c => !!c.created_at },
      { label: 'SMS sent (T-1)', done: c => !!c.created_at },
    ],
  },
  {
    number: 2, label: 'Bounce Response', statuses: ['BOUNCED', 'REASON_DISCOVERED', 'OCR_CONFIRMED'],
    steps: [
      { label: 'NACH bounced', done: c => !!c.bounce_date },
      { label: 'Voice call — reason found', done: c => !!c.reason_code },
      { label: 'OCR confirmed', done: c => !!c.ocr_confidence },
    ],
  },
  {
    number: 3, label: 'Field Resolution', statuses: ['FIELD_PENDING', 'FIELD_DISPATCHED', 'COLLECTED'],
    steps: [
      { label: 'Supervisor approved', done: c => !!c.supervisor_approved_at },
      { label: 'Agent dispatched', done: c => c.field_status === 'DISPATCHED' || !!c.field_receipt_number },
      { label: 'Cash collected', done: c => !!c.field_receipt_number },
    ],
  },
  {
    number: 4, label: 'NACH Rehab', statuses: ['REHAB_ALLOCATED', 'NACH_REREGISTERED'],
    steps: [
      { label: 'AI analysis complete', done: c => !!c.ai_resolution_path },
      { label: 'Tele-caller allocated', done: c => !!c.ai_case_summary },
      { label: 'E-mandate submitted', done: c => !!c.new_nach_bank },
    ],
  },
  {
    number: 5, label: 'Next Cycle', statuses: ['NEXT_CYCLE', 'CLOSED'],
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

export function PhaseTimeline({ caseData }: { caseData: CaseFull }) {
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
            className={`rounded-xl p-3.5 fade-up transition-all duration-200 border ${
              isActive ? 'bg-surface border-accent/40 shadow-sm' :
              isDone   ? 'bg-surface border-border' :
                         'bg-background border-border opacity-60'
            }`}
            style={{ animationDelay: `${idx * 50}ms` }}
          >
            <div className="flex items-center gap-2.5 mb-2">
              <div className={`w-5 h-5 rounded-full flex items-center justify-center shrink-0 text-[10px] font-bold ${
                isDone   ? 'bg-success text-surface' :
                isActive ? 'bg-accent text-accent-foreground' :
                           'bg-default text-muted'
              }`}>
                {isDone ? '✓' : phase.number}
              </div>
              <p className={`text-xs font-semibold flex-1 ${
                isActive ? 'text-accent' : isDone ? 'text-foreground' : 'text-muted'
              }`}>
                {phase.label}
              </p>
              {isActive && (
                <span className="text-[9px] font-bold uppercase tracking-widest text-accent bg-accent-soft px-1.5 py-0.5 rounded">
                  Active
                </span>
              )}
            </div>

            {!isFuture && (
              <div className="space-y-1 pl-7">
                {phase.steps.map(step => (
                  <div key={step.label} className="flex items-center gap-1.5">
                    <span className={`text-[10px] ${step.done(caseData) ? 'text-success' : 'text-border'}`}>
                      {step.done(caseData) ? '✓' : '·'}
                    </span>
                    <p className={`text-[11px] ${step.done(caseData) ? 'text-foreground' : 'text-muted'}`}>
                      {step.label}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )
      })}

      {caseData.case_status === 'FIELD_PENDING' && (
        <Link
          to={`/cases/${caseData.loan_id}/approve`}
          className={buttonVariants({ variant: 'primary' }) + ' w-full mt-3 text-center block'}
        >
          Approve Dispatch →
        </Link>
      )}
      {caseData.case_status === 'REHAB_ALLOCATED' && (
        <Link
          to={`/cases/${caseData.loan_id}/tele`}
          className={buttonVariants({ variant: 'secondary' }) + ' w-full mt-3 text-center block'}
        >
          Tele Dashboard →
        </Link>
      )}
    </div>
  )
}
