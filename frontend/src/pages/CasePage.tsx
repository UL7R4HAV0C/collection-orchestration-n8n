import { useQuery } from '@tanstack/react-query'
import { getRouteApi } from '@tanstack/react-router'
import { activityQuery } from '../api/queries'
import { CaseFrame } from '../components/CaseFrame'
import { byDay, EventList } from '../components/EventList'
import { BankMessage, FieldVisit, MandateRepair, WhyItFailed } from '../components/Evidence'
import { NextStep } from '../components/NextStep'
import { ErrorNote } from '../components/States'
import { day } from '../domain/format'

const route = getRouteApi('/cases/$loanId')

export function CasePage() {
  const { loanId } = route.useParams()
  return (
    <CaseFrame loanId={loanId} showLine heading="Case">
      {(c) => (
        <>
          <div className="case-body">
            <div className="panel evidence">
              <WhyItFailed c={c} />
              <BankMessage c={c} />
              <FieldVisit c={c} />
              <MandateRepair c={c} />
              <History loanId={loanId} />
            </div>
            <aside className="case-side">
              <NextStep c={c} key={c.case_status} />
              {c.payment_link_url?.startsWith('https://') && !c.field_collected_at && (
                <a href={c.payment_link_url} target="_blank" rel="noreferrer">
                  Open the customer's payment link
                </a>
              )}
            </aside>
          </div>
        </>
      )}
    </CaseFrame>
  )
}

function History({ loanId }: { loanId: string }) {
  const { data, error } = useQuery(activityQuery(loanId))
  if (!data && !error) return null
  return (
    <section>
      <h2>History</h2>
      {error ? (
        <ErrorNote error={error} />
      ) : (
        byDay(data ?? [], day).map(([label, events]) => (
          <div key={label} className="history-day">
            <h3>{label}</h3>
            <EventList events={events} />
          </div>
        ))
      )}
    </section>
  )
}
