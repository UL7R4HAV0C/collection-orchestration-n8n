import { ArrowRight } from '@phosphor-icons/react'
import { Link } from '@tanstack/react-router'
import type { CaseSummary } from '../domain/case'
import { days, failure, money } from '../domain/format'
import { TASKS } from '../domain/journey'

function taskRoute(item: CaseSummary) {
  if (item.case_status === 'FIELD_PENDING') return '/cases/$loanId/approve' as const
  if (item.case_status === 'REHAB_ALLOCATED') return '/cases/$loanId/tele' as const
  return '/cases/$loanId' as const
}

/** Every case the automation has handed to a person, most urgent first. */
export function WaitingBoard({ cases, title }: { cases: CaseSummary[]; title: string }) {
  return (
    <section className="board" aria-labelledby="waiting">
      <h2 id="waiting">{title}</h2>
      <ul className="board-list">
        {cases.map((item) => {
          const task = TASKS[item.case_status]
          return (
            <li key={item.loan_id}>
              <span className="task">
                {item.field_status === 'ON_HOLD' && item.case_status === 'FIELD_PENDING'
                  ? 'Visit on hold, decide again'
                  : task?.title}
              </span>
              <span>
                <Link to="/cases/$loanId" params={{ loanId: item.loan_id }}>
                  {item.customer_name ?? item.loan_id}
                </Link>
                {item.risk_priority === 'HIGH' && ', high priority'}
              </span>
              <span>{failure(item)}</span>
              <b className="num">{money(item.emi_amount)}</b>
              <span className="num late">{days(item.days_since_bounce)}</span>
              <Link to={taskRoute(item)} params={{ loanId: item.loan_id }} className="button">
                {task?.button} <ArrowRight size={18} weight="bold" aria-hidden />
                <span className="sr-only"> for {item.customer_name ?? item.loan_id}</span>
              </Link>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
