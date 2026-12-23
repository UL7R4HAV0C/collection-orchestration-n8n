import { ArrowLeft } from '@phosphor-icons/react'
import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { type ReactNode, useEffect, useRef } from 'react'
import { ApiError } from '../api/client'
import { caseQuery, useLastActionError } from '../api/queries'
import type { CaseFull } from '../domain/case'
import { money, phone } from '../domain/format'
import { CaseLine } from './Line'
import { ErrorNote, LoadError, Loading, Stale } from './States'
import { HighPriority, StatusTag } from './Tags'
import { usePageTitle } from './usePageTitle'

/** Loads one case and handles loading, missing and failed states for every case page. */
export function CaseFrame({
  loanId,
  backToCase = false,
  showLine = false,
  heading,
  children,
}: {
  loanId: string
  backToCase?: boolean
  showLine?: boolean
  /** Names the page in the browser tab. */
  heading?: string
  children: (c: CaseFull) => ReactNode
}) {
  const { data: c, error, refetch } = useQuery(caseQuery(loanId))
  const actionError = useLastActionError(loanId)

  const back = backToCase ? (
    <Link to="/cases/$loanId" params={{ loanId }} className="back">
      <ArrowLeft size={18} weight="bold" aria-hidden /> Full case
    </Link>
  ) : (
    <Link to="/" className="back">
      <ArrowLeft size={18} weight="bold" aria-hidden /> All cases
    </Link>
  )

  usePageTitle(c ? `${heading ?? 'Case'}, ${c.customer_name ?? loanId}` : loanId)

  // Confirming an action replaces the button that had focus, so move on to the new next step.
  const status = c?.case_status
  const shown = useRef(status)
  useEffect(() => {
    const changed = shown.current && status !== shown.current
    shown.current = status
    if (!changed) return
    const timer = setTimeout(() => {
      if (document.activeElement === document.body) document.getElementById('next-step')?.focus()
    }, 50)
    return () => clearTimeout(timer)
  }, [status])

  if (!c) {
    const missing = error instanceof ApiError && error.status === 404
    return (
      <>
        <div className="band on-dark">
          {back}
          <h1>{missing ? 'No case with this loan ID' : loanId}</h1>
        </div>
        {missing ? (
          <div className="panel empty">
            <p>{loanId} is not in the system. Check the link, or find the case by name.</p>
            <Link to="/" className="button">
              See all cases
            </Link>
          </div>
        ) : error ? (
          <LoadError error={error} retry={refetch} />
        ) : (
          <Loading label="Loading the case" heights={[420]} />
        )}
      </>
    )
  }

  return (
    <>
      <div className="band on-dark">
        {back}
        <header className="case-title">
          <h1>{c.customer_name ?? 'Name not recorded'}</h1>
          <span className="amount">
            <small>EMI</small> {money(c.emi_amount)}
          </span>
          <div className="meta">
            <StatusTag
              status={c.case_status}
              onHold={c.case_status === 'FIELD_PENDING' && c.field_status === 'ON_HOLD'}
            />
            <HighPriority risk={c.risk_priority} />
            <span>{c.loan_id}</span>
            <span>{phone(c.customer_phone)}</span>
          </div>
        </header>
        {showLine && <CaseLine value={c} />}
      </div>
      <Stale error={error} />
      {actionError && (
        <div className="stale-note">
          <ErrorNote error={actionError} />
        </div>
      )}
      {children(c)}
    </>
  )
}
