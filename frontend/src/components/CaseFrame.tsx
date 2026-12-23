import { ArrowLeft } from '@phosphor-icons/react'
import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'
import { ApiError } from '../api/client'
import { caseQuery } from '../api/queries'
import type { CaseFull } from '../domain/case'
import { money, phone } from '../domain/format'
import { CaseLine } from './Line'
import { LoadError, Loading } from './States'
import { HighPriority, StatusTag } from './Tags'

/** Loads one case and handles loading, missing and failed states for every case page. */
export function CaseFrame({
  loanId,
  backToCase = false,
  showLine = false,
  children,
}: {
  loanId: string
  backToCase?: boolean
  showLine?: boolean
  children: (c: CaseFull) => ReactNode
}) {
  const { data: c, error, refetch } = useQuery(caseQuery(loanId))

  const back = backToCase ? (
    <Link to="/cases/$loanId" params={{ loanId }} className="back">
      <ArrowLeft size={18} weight="bold" aria-hidden /> Full case
    </Link>
  ) : (
    <Link to="/" className="back">
      <ArrowLeft size={18} weight="bold" aria-hidden /> All cases
    </Link>
  )

  if (!c) {
    if (error instanceof ApiError && error.status === 404) {
      return (
        <div className="panel empty">
          <h1>No case with this loan ID</h1>
          <p>{loanId} is not in the system. Check the link, or find the case by name.</p>
          <Link to="/" className="button">
            See all cases
          </Link>
        </div>
      )
    }
    if (error) return <LoadError error={error} retry={refetch} />
    return <Loading label="Loading the case" heights={[72, 170, 420]} />
  }

  return (
    <>
      <div className="band on-dark">
        {back}
        <header className="case-title">
          <h1>{c.customer_name ?? 'Name not recorded'}</h1>
          <span className="amount">{money(c.emi_amount)}</span>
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
      {children(c)}
    </>
  )
}
