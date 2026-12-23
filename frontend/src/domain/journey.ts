import type { CaseFull, CaseStatus, CaseSummary } from './case'

export type StopId = 'pre-due' | 'bounce' | 'field' | 'mandate' | 'next'

export interface Stop {
  id: StopId
  name: string
  statuses: CaseStatus[]
}

export const STOPS: Stop[] = [
  { id: 'pre-due', name: 'Pre-due', statuses: ['PRE_DUE'] },
  { id: 'bounce', name: 'Bounce response', statuses: ['BOUNCED', 'REASON_DISCOVERED', 'OCR_CONFIRMED'] },
  { id: 'field', name: 'Field visit', statuses: ['FIELD_PENDING', 'FIELD_DISPATCHED', 'COLLECTED'] },
  { id: 'mandate', name: 'Mandate repair', statuses: ['REHAB_ALLOCATED', 'NACH_REREGISTERED'] },
  { id: 'next', name: 'Next debit', statuses: ['NEXT_CYCLE', 'CLOSED'] },
]

export const STATUS_LABEL: Record<CaseStatus, string> = {
  PRE_DUE: 'No bounce recorded',
  BOUNCED: 'Payment bounced',
  REASON_DISCOVERED: 'Reason found',
  OCR_CONFIRMED: 'Bank message checked',
  FIELD_PENDING: 'Awaiting approval',
  FIELD_DISPATCHED: 'Agent sent',
  COLLECTED: 'Payment collected',
  REHAB_ALLOCATED: 'Needs new mandate',
  NACH_REREGISTERED: 'Mandate submitted',
  NEXT_CYCLE: 'Debit to confirm',
  CLOSED: 'Closed',
}

export interface Task {
  title: string
  button: string
}

/** Statuses where the automation has stopped and only a person can move the case on. */
export const TASKS: Partial<Record<CaseStatus, Task>> = {
  FIELD_PENDING: { title: 'Approve the field visit', button: 'Review visit' },
  FIELD_DISPATCHED: { title: 'Confirm the cash is in', button: 'Confirm cash' },
  REHAB_ALLOCATED: { title: 'Call and set up a new mandate', button: 'Set up mandate' },
  NEXT_CYCLE: { title: 'Confirm the next debit cleared', button: 'Confirm debit' },
}

export function stopIndex(status: CaseStatus): number {
  return STOPS.findIndex((stop) => stop.statuses.includes(status))
}

export function needsPerson(status: CaseStatus): boolean {
  return status in TASKS
}

/** The bounced instalment has been paid, even if the case is still open. */
export function isCollected(status: CaseStatus): boolean {
  return ['COLLECTED', 'REHAB_ALLOCATED', 'NACH_REREGISTERED', 'NEXT_CYCLE', 'CLOSED'].includes(status)
}

/** Highest priority first, then the longest overdue. */
export function byUrgency(a: CaseSummary, b: CaseSummary): number {
  const risk = Number(b.risk_priority === 'HIGH') - Number(a.risk_priority === 'HIGH')
  return risk || (b.days_since_bounce ?? -1) - (a.days_since_bounce ?? -1)
}

export interface StopSummary extends Stop {
  count: number
  waiting: number
  amount: number
}

export function summariseStops(cases: CaseSummary[]): StopSummary[] {
  return STOPS.map((stop) => {
    const here = cases.filter((item) => stop.statuses.includes(item.case_status))
    return {
      ...stop,
      count: here.length,
      waiting: here.filter((item) => needsPerson(item.case_status)).length,
      amount: here
        .filter((item) => item.case_status !== 'CLOSED')
        .reduce((sum, item) => sum + Number(item.emi_amount ?? 0), 0),
    }
  })
}

export interface Step {
  label: string
  done: boolean
}

/** A step counts as done only when the case record holds proof of it. */
export function stepsFor(stop: StopId, c: CaseFull): Step[] {
  switch (stop) {
    case 'pre-due':
      return []
    case 'bounce':
      return [
        { label: 'Payment bounced', done: !!c.bounce_date },
        { label: 'Reason found', done: !!c.reason_code },
        { label: 'Bank message checked', done: c.ocr_confidence != null },
      ]
    case 'field':
      return [
        { label: 'Visit approved', done: !!c.supervisor_approved_at },
        { label: 'Payment collected', done: !!c.field_collected_at },
      ]
    case 'mandate':
      return [
        { label: 'Case analysed', done: !!c.ai_resolution_path },
        { label: 'Mandate submitted', done: !!c.new_nach_bank && c.case_status !== 'REHAB_ALLOCATED' },
      ]
    case 'next':
      return [{ label: 'Debit cleared', done: !!c.case_closed_at }]
  }
}

export type SortKey = 'urgency' | 'customer' | 'amount' | 'overdue' | 'updated'
export type SortDirection = 'asc' | 'desc'

export interface CaseFilter {
  text?: string
  stop?: StopId
  status?: CaseStatus
  high?: boolean
  sort?: SortKey
  dir?: SortDirection
}

const COMPARE: Record<SortKey, (a: CaseSummary, b: CaseSummary) => number> = {
  urgency: byUrgency,
  customer: (a, b) => (a.customer_name ?? '').localeCompare(b.customer_name ?? ''),
  amount: (a, b) => Number(a.emi_amount ?? 0) - Number(b.emi_amount ?? 0),
  overdue: (a, b) => (a.days_since_bounce ?? -1) - (b.days_since_bounce ?? -1),
  updated: (a, b) => a.updated_at.localeCompare(b.updated_at),
}

export function selectCases(cases: CaseSummary[], filter: CaseFilter): CaseSummary[] {
  const text = filter.text?.trim().toLowerCase()
  const stop = STOPS.find((item) => item.id === filter.stop)
  const sort = filter.sort ?? 'urgency'
  const sign = filter.dir === 'desc' ? -1 : 1
  return cases
    .filter((c) => !stop || stop.statuses.includes(c.case_status))
    .filter((c) => !filter.status || c.case_status === filter.status)
    .filter((c) => !filter.high || c.risk_priority === 'HIGH')
    .filter(
      (c) =>
        !text ||
        [c.customer_name, c.loan_id, c.customer_phone].some((field) => field?.toLowerCase().includes(text)),
    )
    .sort((a, b) => sign * COMPARE[sort](a, b))
}
