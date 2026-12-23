import { describe, expect, it } from 'vitest'
import { parseFilter } from '../router'
import type { CaseFull, CaseSummary } from './case'
import { CASE_STATUSES } from './case'
import { confidence, day, duration, failure, money, phone, readable } from './format'
import { STOPS, selectCases, stepsFor, stopIndex, summariseStops } from './journey'

const make = (value: Partial<CaseSummary>) =>
  ({
    emi_amount: 1000,
    risk_priority: 'NORMAL',
    case_status: 'BOUNCED',
    loan_id: 'L',
    updated_at: '',
    ...value,
  }) as CaseSummary

describe('format', () => {
  it('uses Indian grouping and never shows a made-up zero', () => {
    expect(money(137650)).toBe('₹1,37,650')
    expect(money(12400.5)).toBe('₹12,400.50')
    expect(money(null)).toBe('Not recorded')
  })
  it('turns codes into words and leaves sentences alone', () => {
    expect(readable('CUSTOMER_STATED_ACCT_SEIZED')).toBe('Customer stated account seized')
    expect(readable('NACH_REREGISTRATION')).toBe('NACH reregistration')
    expect(readable('Account blocked — legal hold')).toBe('Account blocked — legal hold')
  })
  it('reads both confidence formats', () => {
    expect(confidence('0.96')).toBe('96%')
    expect(confidence('HIGH')).toBe('High')
    expect(confidence(null)).toBeNull()
  })
  it('shows days in Indian time', () => {
    expect(day('2026-05-26 20:00:00+00:00')).toBe('27 May 2026')
    expect(day('nonsense')).toBe('Not recorded')
  })
  it('explains a bare bank code and an unfinished run', () => {
    expect(failure({ reason_code: null, nach_return_code: 'RTRN-005' })).toBe(
      'Reason not known yet (bank code RTRN-005)',
    )
    expect(failure({ reason_code: null, nach_return_code: 'ACCOUNT_FROZEN' })).toBe('Account frozen')
    expect(duration(null, 'crashed')).toBe('length not recorded')
    expect(duration(null, 'waiting')).toBe('not finished yet')
  })
  it('spaces Indian numbers', () => expect(phone('+910000000001')).toBe('+91 00000 00001'))
})

describe('journey', () => {
  it('gives every status exactly one stop', () => {
    expect(STOPS.flatMap((stop) => stop.statuses).sort()).toEqual([...CASE_STATUSES].sort())
    for (const status of CASE_STATUSES) expect(stopIndex(status)).toBeGreaterThanOrEqual(0)
  })
  it('does not count closed cases as money outstanding', () => {
    const next = summariseStops([make({ case_status: 'NEXT_CYCLE' }), make({ case_status: 'CLOSED' })])[4]
    expect(next).toMatchObject({ count: 2, waiting: 1, amount: 1000 })
  })
  it('marks a step done only when the record proves it', () => {
    const c = { bounce_date: '2026-05-01', reason_code: null, ocr_confidence: 0 } as CaseFull
    expect(stepsFor('bounce', c).map((step) => step.done)).toEqual([true, false, true])
    expect(stepsFor('pre-due', c)).toEqual([])
  })
  it('sorts by priority, then by age, and does not reorder its input', () => {
    const cases = [
      make({ loan_id: 'old', days_since_bounce: 90 }),
      make({ loan_id: 'high', risk_priority: 'HIGH', days_since_bounce: 2 }),
      make({ loan_id: 'new', days_since_bounce: 1 }),
    ]
    expect(selectCases(cases, {}).map((c) => c.loan_id)).toEqual(['high', 'old', 'new'])
    expect(cases[0]?.loan_id).toBe('old')
  })
  it('combines filters', () => {
    const cases = [
      make({ customer_name: 'Anita Rao' }),
      make({ customer_name: 'Anil', case_status: 'PRE_DUE' }),
    ]
    expect(selectCases(cases, { text: ' ani ', stop: 'bounce' })).toHaveLength(1)
    expect(selectCases(cases, { text: 'zz' })).toHaveLength(0)
  })
})

it('ignores unknown filters in a link', () => {
  expect(parseFilter({ stop: 'moon', status: 'BOUNCED', sort: 'x', dir: 'desc', text: 7 })).toEqual({
    status: 'BOUNCED',
    dir: 'desc',
    text: '7',
  })
})
