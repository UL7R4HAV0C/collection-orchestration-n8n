import { ArrowDown, ArrowUp, CaretUpDown, MagnifyingGlass } from '@phosphor-icons/react'
import { useQuery } from '@tanstack/react-query'
import { getRouteApi, Link, useNavigate } from '@tanstack/react-router'
import { useEffect, useMemo, useRef, useState } from 'react'
import { casesQuery } from '../api/queries'
import { NetworkLine } from '../components/Line'
import { PageHead } from '../components/PageHead'
import { Select } from '../components/Select'
import { Empty, LoadError, Loading } from '../components/States'
import { HighPriority, StatusTag } from '../components/Tags'
import { WaitingBoard } from '../components/WaitingBoard'
import { CASE_STATUSES, type CaseStatus } from '../domain/case'
import { day, days, failure, money } from '../domain/format'
import {
  byUrgency,
  type CaseFilter,
  isCollected,
  needsPerson,
  type SortKey,
  STATUS_LABEL,
  STOPS,
  selectCases,
  summariseStops,
} from '../domain/journey'

const route = getRouteApi('/')

const STATUS_OPTIONS = [
  { value: 'all', label: 'Every status' },
  ...CASE_STATUSES.map((status) => ({ value: status, label: STATUS_LABEL[status] })),
]

export function CasesPage() {
  const filter = route.useSearch()
  const navigate = useNavigate({ from: '/' })
  const { data, error, refetch } = useQuery(casesQuery)
  // Router updates arrive a moment later, so typing keeps its own state.
  const [text, setText] = useState(filter.text ?? '')
  const box = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (document.activeElement !== box.current) setText(filter.text ?? '')
  }, [filter.text])
  const stops = useMemo(() => summariseStops(data ?? []), [data])

  if (!data) {
    return (
      <>
        <PageHead title="Cases" />
        {error ? (
          <LoadError error={error} retry={refetch} />
        ) : (
          <Loading label="Loading cases" heights={[320, 400]} />
        )}
      </>
    )
  }

  const set = (change: Partial<CaseFilter>) =>
    navigate({ search: { ...filter, ...change }, replace: true, resetScroll: false })

  const stop = STOPS.find((item) => item.id === filter.stop)
  const waiting = data
    .filter((item) => needsPerson(item.case_status) && (!stop || stop.statuses.includes(item.case_status)))
    .sort(byUrgency)
  const place = stop ? ` at ${stop.name.toLowerCase()}` : ''
  const open = data.filter((item) => item.case_status !== 'CLOSED')
  const uncollected = open
    .filter((item) => item.bounce_date && !isCollected(item.case_status))
    .reduce((sum, item) => sum + Number(item.emi_amount ?? 0), 0)
  const rows = selectCases(data, filter)
  const filtered = !!(filter.text || filter.stop || filter.status || filter.high)

  if (!data.length) {
    return (
      <div className="panel">
        <Empty title="No cases yet">
          <p>
            Cases appear here when a loan comes due. For a demo, run <code>scripts/seed_demo_cases.py</code>.
          </p>
        </Empty>
      </div>
    )
  }

  return (
    <div className="home">
      <PageHead
        title={`${open.length} open ${open.length === 1 ? 'case' : 'cases'}`}
        text={`${money(uncollected)} bounced and not yet collected`}
      >
        <NetworkLine
          stops={stops}
          selected={filter.stop}
          onSelect={(next) => set({ stop: next, status: undefined })}
        />
      </PageHead>

      {waiting.length > 0 ? (
        <WaitingBoard
          cases={waiting}
          title={`${waiting.length === 1 ? '1 case needs' : `${waiting.length} cases need`} a person${place}`}
        />
      ) : (
        <p className="note">No case{place} needs a person right now.</p>
      )}

      <section className="panel" aria-labelledby="all-cases">
        <h2 id="all-cases">
          {stop ? `${stop.name}, ${rows.length} ${rows.length === 1 ? 'case' : 'cases'}` : 'All cases'}
        </h2>
        <div className="table-tools">
          <div className="input-icon search">
            <MagnifyingGlass size={18} weight="bold" aria-hidden />
            <input
              ref={box}
              type="search"
              className="input"
              aria-label="Search cases"
              placeholder="Name, loan ID or phone"
              value={text}
              onChange={(event) => {
                setText(event.target.value)
                set({ text: event.target.value || undefined })
              }}
            />
          </div>
          <Select
            label="Status"
            value={filter.status ?? 'all'}
            options={STATUS_OPTIONS}
            onChange={(value) =>
              set({ status: value === 'all' ? undefined : (value as CaseStatus), stop: undefined })
            }
          />
          <label className="check">
            <input
              type="checkbox"
              checked={!!filter.high}
              onChange={(event) => set({ high: event.target.checked || undefined })}
            />
            High priority only
          </label>
          {filtered && (
            <button
              type="button"
              className="button quiet"
              onClick={() => {
                setText('')
                set({ text: undefined, stop: undefined, status: undefined, high: undefined })
              }}
            >
              Clear filters
            </button>
          )}
        </div>
        <p className="sr-only" role="status">
          {rows.length} cases shown
        </p>
        {rows.length ? (
          <div className="table-scroll">
            <table className="cards-on-phone">
              <thead>
                <tr>
                  <SortHeader id="customer" filter={filter} set={set}>
                    Customer
                  </SortHeader>
                  <th>Status</th>
                  <th>Why it failed</th>
                  <SortHeader id="amount" filter={filter} set={set} numeric>
                    EMI
                  </SortHeader>
                  <SortHeader id="overdue" filter={filter} set={set} numeric>
                    Since bounce
                  </SortHeader>
                  <SortHeader id="updated" filter={filter} set={set} numeric>
                    Last change
                  </SortHeader>
                </tr>
              </thead>
              <tbody>
                {rows.map((item) => (
                  <tr key={item.loan_id}>
                    <td>
                      <Link to="/cases/$loanId" params={{ loanId: item.loan_id }}>
                        {item.customer_name ?? 'Name not recorded'}
                      </Link>
                      <span className="sub">{item.loan_id}</span>
                    </td>
                    <td>
                      <StatusTag
                        status={item.case_status}
                        onHold={item.case_status === 'FIELD_PENDING' && item.field_status === 'ON_HOLD'}
                      />
                      <span className="sub">
                        <HighPriority risk={item.risk_priority} />
                      </span>
                    </td>
                    <td className="why">{item.bounce_date ? failure(item) : 'Has not bounced'}</td>
                    <td className="num">
                      <b>{money(item.emi_amount)}</b>
                    </td>
                    <td className="num">{days(item.days_since_bounce)}</td>
                    <td className="num">{day(item.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty title="No case matches">
            <p>Try a shorter name, or clear the filters to see all {data.length} cases.</p>
          </Empty>
        )}
      </section>
    </div>
  )
}

function SortHeader({
  id,
  filter,
  set,
  numeric,
  children,
}: {
  id: SortKey
  filter: CaseFilter
  set: (change: Partial<CaseFilter>) => void
  numeric?: boolean
  children: string
}) {
  const active = filter.sort === id
  const descending = active && filter.dir === 'desc'
  const Mark = !active ? CaretUpDown : descending ? ArrowDown : ArrowUp
  const first = numeric ? 'desc' : 'asc'
  return (
    <th
      className={numeric ? 'num' : ''}
      aria-sort={active ? (descending ? 'descending' : 'ascending') : undefined}
    >
      <button
        type="button"
        onClick={() => set({ sort: id, dir: active ? (descending ? 'asc' : 'desc') : first })}
      >
        {children}
        <Mark size={14} weight="bold" aria-hidden />
      </button>
    </th>
  )
}
