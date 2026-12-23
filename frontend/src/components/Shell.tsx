import { WifiSlash } from '@phosphor-icons/react'
import { useQuery } from '@tanstack/react-query'
import { Link, Outlet } from '@tanstack/react-router'
import { casesQuery } from '../api/queries'

const clock = new Intl.DateTimeFormat('en-IN', {
  hour: 'numeric',
  minute: '2-digit',
  second: '2-digit',
  timeZone: 'Asia/Kolkata',
})

export function Shell() {
  const { data, isError, dataUpdatedAt } = useQuery(casesQuery)
  const pending = data?.filter((item) => item.case_status === 'FIELD_PENDING').length ?? 0

  return (
    <>
      <a href="#main" className="skip button">
        Skip to content
      </a>
      <header className="masthead on-dark">
        <Link to="/" className="brand">
          <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
            <path d="M0 15h30" stroke="#fff" strokeWidth="5" />
            <circle cx="15" cy="15" r="8" fill="#073b32" stroke="#fff" strokeWidth="5" />
          </svg>
          Collections
        </Link>
        <nav className="nav" aria-label="Main">
          <Link to="/" activeOptions={{ exact: true, includeSearch: false }}>
            Cases
          </Link>
          <Link to="/approvals">
            Approvals
            {pending > 0 && (
              <span className="count">
                {pending}
                <span className="sr-only"> waiting</span>
              </span>
            )}
          </Link>
          <Link to="/activity">Activity</Link>
          <Link to="/executions">Automation</Link>
        </nav>
        {isError ? (
          <p className="freshness stale" role="status">
            <WifiSlash size={20} weight="bold" aria-hidden /> Not updating
          </p>
        ) : (
          dataUpdatedAt > 0 && <p className="freshness">Updated {clock.format(dataUpdatedAt)}</p>
        )}
      </header>
      <main className="page" id="main" tabIndex={-1}>
        <Outlet />
      </main>
    </>
  )
}
