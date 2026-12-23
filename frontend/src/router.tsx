import { createRootRoute, createRoute, createRouter, Link, type RouterHistory } from '@tanstack/react-router'
import { PageHead } from './components/PageHead'
import { Shell } from './components/Shell'
import { CASE_STATUSES } from './domain/case'
import { type CaseFilter, STOPS } from './domain/journey'
import { ActivityPage } from './pages/ActivityPage'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { ApprovePage } from './pages/ApprovePage'
import { CasePage } from './pages/CasePage'
import { CasesPage } from './pages/CasesPage'
import { MandatePage } from './pages/MandatePage'
import { RunsPage } from './pages/RunsPage'

const SORTS = ['customer', 'amount', 'overdue', 'updated'] as const

function oneOf<T extends string>(allowed: readonly T[], value: unknown): T | undefined {
  return allowed.find((item) => item === value)
}

/** Keeps only filters we understand, so an old or edited link still opens. */
export function parseFilter(raw: Record<string, unknown>): CaseFilter {
  const text = raw.text == null ? '' : String(raw.text)
  const parsed: CaseFilter = {
    text: text || undefined,
    stop: oneOf(
      STOPS.map((stop) => stop.id),
      raw.stop,
    ),
    status: oneOf(CASE_STATUSES, raw.status),
    high: raw.high === true || undefined,
    sort: oneOf(SORTS, raw.sort),
    dir: oneOf(['asc', 'desc'] as const, raw.dir),
  }
  return Object.fromEntries(Object.entries(parsed).filter(([, value]) => value !== undefined))
}

const root = createRootRoute({
  component: Shell,
  notFoundComponent: () => (
    <>
      <PageHead title="This page does not exist" text="The link may be old or mistyped." />
      <div className="panel">
        <Link to="/" className="button">
          See all cases
        </Link>
      </div>
    </>
  ),
})

const parent = { getParentRoute: () => root }

const routeTree = root.addChildren([
  createRoute({ ...parent, path: '/', component: CasesPage, validateSearch: parseFilter }),
  createRoute({ ...parent, path: '/cases/$loanId', component: CasePage }),
  createRoute({ ...parent, path: '/cases/$loanId/approve', component: ApprovePage }),
  createRoute({ ...parent, path: '/cases/$loanId/tele', component: MandatePage }),
  createRoute({ ...parent, path: '/approvals', component: ApprovalsPage }),
  createRoute({ ...parent, path: '/activity', component: ActivityPage }),
  createRoute({
    ...parent,
    path: '/executions',
    component: RunsPage,
    validateSearch: (raw: Record<string, unknown>): { run?: string } =>
      raw.run == null ? {} : { run: String(raw.run) },
  }),
])

export const createAppRouter = (history?: RouterHistory) =>
  createRouter({ routeTree, history, scrollRestoration: true })

export const router = createAppRouter()

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}
