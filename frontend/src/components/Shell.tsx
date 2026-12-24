import { SignOut, WifiSlash } from '@phosphor-icons/react'
import { useQuery } from '@tanstack/react-query'
import { Link, Outlet } from '@tanstack/react-router'
import { casesQuery } from '../api/queries'
import { meQuery, useSignOut } from '../api/session'
import { ROLE_LABEL, type User } from '../domain/roles'
import { SignInPage } from '../pages/SignInPage'
import { LoadError, Loading } from './States'

const clock = new Intl.DateTimeFormat('en-IN', {
  hour: 'numeric',
  minute: '2-digit',
  second: '2-digit',
  timeZone: 'Asia/Kolkata',
})

export function Shell() {
  const me = useQuery(meQuery)
  if (me.data) return <SignedIn user={me.data} />
  return (
    <>
      <header className="masthead on-dark">
        <Brand />
      </header>
      <main className="page" id="main">
        {me.isPending ? (
          <Loading label="Checking who is signed in" heights={[180, 320]} />
        ) : me.isError ? (
          <LoadError error={me.error} retry={() => me.refetch()} />
        ) : (
          <SignInPage />
        )}
      </main>
    </>
  )
}

function Brand() {
  return (
    <Link to="/" className="brand">
      <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
        <path d="M0 15h30" stroke="#fff" strokeWidth="5" />
        <circle cx="15" cy="15" r="8" fill="#073b32" stroke="#fff" strokeWidth="5" />
      </svg>
      Collections
    </Link>
  )
}

function SignedIn({ user }: { user: User }) {
  const { data, isError, dataUpdatedAt } = useQuery(casesQuery)
  const signOut = useSignOut()
  const pending = data?.filter((item) => item.case_status === 'FIELD_PENDING').length ?? 0

  return (
    <>
      <a href="#main" className="skip button">
        Skip to content
      </a>
      <header className="masthead on-dark">
        <Brand />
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
        <div className="who">
          <span>
            {user.name}, {ROLE_LABEL[user.role].toLowerCase()}
          </span>
          {/* id 0: the login is switched off on this computer */}
          {user.id !== 0 && (
            <button type="button" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
              <SignOut size={20} weight="bold" aria-hidden /> Sign out
            </button>
          )}
          {signOut.isError && <span role="alert">Could not sign out. Try again.</span>}
        </div>
      </header>
      <main className="page" id="main" tabIndex={-1}>
        <Outlet />
      </main>
    </>
  )
}
