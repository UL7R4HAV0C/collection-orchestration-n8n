import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { casesQuery } from '../api/queries'
import { Empty, LoadError, Loading } from '../components/States'
import { WaitingBoard } from '../components/WaitingBoard'
import { money } from '../domain/format'
import { byUrgency } from '../domain/journey'

export function ApprovalsPage() {
  const { data, error, refetch } = useQuery(casesQuery)
  if (!data) {
    return error ? (
      <LoadError error={error} retry={refetch} />
    ) : (
      <Loading label="Loading approvals" heights={[48, 220]} />
    )
  }
  const pending = data.filter((item) => item.case_status === 'FIELD_PENDING').sort(byUrgency)
  const sent = data.filter((item) => item.case_status === 'FIELD_DISPATCHED').sort(byUrgency)

  return (
    <div className="home">
      <div className="band on-dark">
        <header className="page-head">
          <div>
            <h1>Field visits</h1>
            <p>No agent leaves until a supervisor approves the visit.</p>
          </div>
        </header>
      </div>
      {pending.length > 0 && <WaitingBoard cases={pending} title="Waiting for your approval" />}
      <section className="panel">
        <h2>Agents out now</h2>
        {sent.length ? (
          <ul className="events">
            {sent.map((item) => (
              <li key={item.loan_id} style={{ gridTemplateColumns: 'minmax(0, 1fr) auto' }}>
                <span>
                  <Link to="/cases/$loanId" params={{ loanId: item.loan_id }}>
                    {item.customer_name ?? item.loan_id}
                  </Link>
                  <span className="sub">{item.field_agent_name ?? 'Agent not recorded'}</span>
                </span>
                <b>{money(item.emi_amount)}</b>
              </li>
            ))}
          </ul>
        ) : (
          <Empty title="Nobody is out">
            <p>
              {pending.length
                ? 'Approve a visit above to send an agent.'
                : 'Visits appear here after a case has been checked.'}
            </p>
          </Empty>
        )}
      </section>
    </div>
  )
}
