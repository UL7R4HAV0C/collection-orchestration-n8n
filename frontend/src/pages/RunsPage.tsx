import { CheckCircle, CircleDashed, Clock, XCircle } from '@phosphor-icons/react'
import { useQuery } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { useEffect, useRef } from 'react'
import { runQuery, runsQuery } from '../api/queries'
import { PageHead } from '../components/PageHead'
import { Empty, ErrorNote, LoadError, Loading, Stale } from '../components/States'
import { dayTime, duration } from '../domain/format'

const route = getRouteApi('/executions')

const STATES: Record<string, [label: string, tone: string]> = {
  success: ['Finished', ''],
  error: ['Failed', 'error'],
  crashed: ['Crashed', 'error'],
  canceled: ['Stopped', 'open'],
  running: ['Running', 'open'],
  waiting: ['Waiting', 'open'],
  new: ['Queued', 'open'],
}

function State({ status }: { status: string }) {
  const [label, tone] = STATES[status] ?? [status, 'open']
  const Mark = tone === 'error' ? XCircle : tone === 'open' ? Clock : CheckCircle
  return (
    <span className={`state ${tone}`}>
      <Mark size={18} weight="fill" aria-hidden /> {label}
    </span>
  )
}

export function RunsPage() {
  const { run } = route.useSearch()
  const { data, error, refetch } = useQuery(runsQuery)
  return (
    <>
      <PageHead
        title="Automation runs"
        text="The last 50 workflow runs in n8n. Open one to see which steps ran."
      />
      {data && <Stale error={error} />}
      {!data ? (
        error ? (
          <LoadError error={error} retry={refetch} />
        ) : (
          <Loading label="Loading runs" heights={[420]} />
        )
      ) : !data.length ? (
        <div className="panel">
          <Empty title="No runs recorded">
            <p>n8n keeps runs for a limited time. A new one appears as soon as a workflow starts.</p>
          </Empty>
        </div>
      ) : (
        <div className="runs">
          <ul className="panel">
            {data.map((item) => (
              <li key={item.id}>
                <Link
                  to="/executions"
                  search={{ run: String(item.id) }}
                  resetScroll={false}
                  className="run-row"
                  activeOptions={{ includeSearch: true }}
                >
                  <b>{item.workflow_name}</b>
                  <State status={item.status} />
                  <span className="sub">{dayTime(item.started_at)}</span>
                </Link>
              </li>
            ))}
          </ul>
          <div className={`panel run-detail ${run ? 'open' : ''}`}>
            {run ? (
              <RunDetail id={run} key={run} />
            ) : (
              <Empty title="Choose a run">
                <p>Its steps, and any error, will show here.</p>
              </Empty>
            )}
          </div>
        </div>
      )}
    </>
  )
}

function RunDetail({ id }: { id: string }) {
  const { data, error } = useQuery(runQuery(id))
  const heading = useRef<HTMLHeadingElement>(null)
  const loaded = !!data
  useEffect(() => {
    if (loaded) heading.current?.focus()
  }, [loaded])
  if (!data && error) return <ErrorNote error={error} />
  if (!data) return <Loading label="Loading the run" heights={[40, 300]} />
  return (
    <>
      <h2 ref={heading} tabIndex={-1}>
        {data.workflow_name}
      </h2>
      <Stale error={error} />
      <p className="run-meta">
        <State status={data.status} />{' '}
        <span>
          {dayTime(data.started_at)}, {duration(data.duration_ms, data.status)}
        </span>
      </p>
      <ol className="run-steps">
        {data.nodes.map((node) => {
          const Mark = node.status === 'ok' ? CheckCircle : node.status === 'error' ? XCircle : CircleDashed
          return (
            <li key={node.name} className={node.status}>
              <Mark size={20} weight={node.status === 'not_run' ? 'regular' : 'fill'} aria-hidden />
              <span>
                {node.name}
                {node.status === 'not_run' && ' (did not run)'}
                {node.error && <span className="sub">{node.error}</span>}
              </span>
            </li>
          )
        })}
      </ol>
    </>
  )
}
