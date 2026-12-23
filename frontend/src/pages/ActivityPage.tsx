import { useQuery } from '@tanstack/react-query'
import { activityQuery } from '../api/queries'
import { byDay, EventList } from '../components/EventList'
import { PageHead } from '../components/PageHead'
import { Empty, LoadError, Loading, Stale } from '../components/States'
import { day } from '../domain/format'

export function ActivityPage() {
  const { data, error, refetch } = useQuery(activityQuery())
  return (
    <>
      <PageHead title="Activity" text="The latest 200 events with a recorded time." />
      {data && <Stale error={error} />}
      {data ? (
        <div className="panel">
          {data.length ? (
            byDay(data, day).map(([label, events]) => (
              <section key={label} className="day">
                <h2>{label}</h2>
                <EventList events={events} showCase />
              </section>
            ))
          ) : (
            <Empty title="Nothing has happened yet">
              <p>Bounces, messages, calls and payments will be listed here.</p>
            </Empty>
          )}
        </div>
      ) : error ? (
        <LoadError error={error} retry={refetch} />
      ) : (
        <Loading label="Loading activity" heights={[480]} />
      )}
    </>
  )
}
