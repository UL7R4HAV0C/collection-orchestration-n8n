import { QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, RouterProvider } from '@tanstack/react-router'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createQueryClient } from '../api/queries'
import { createAppRouter } from '../router'

const base = {
  loan_id: 'LOAN-1',
  customer_name: 'Rajan Krishnan',
  customer_phone: '+910000000001',
  emi_amount: 15200,
  risk_priority: 'HIGH',
  bounce_date: '2026-05-17T11:31:08Z',
  days_since_bounce: 12,
  field_agent_name: 'Ramesh',
  created_at: '2026-05-01T00:00:00Z',
  updated_at: '2026-05-20T00:00:00Z',
}

let replies: Record<string, [status: number, body: unknown]>
const staff = (role: string) => ({ id: 1, username: 'vikram', name: 'Vikram', role })
let sent: { path: string; body: unknown }[]

beforeEach(() => {
  sent = []
  replies = { '/api/activity': [200, []], '/api/me': [200, staff('admin')] }
  vi.stubGlobal('scrollTo', () => {})
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const path = new URL(url, 'http://dashboard').pathname
    if (init?.method === 'POST') sent.push({ path, body: JSON.parse(String(init.body)) })
    const [status, body] = replies[path] ?? [404, { detail: 'Case not found' }]
    return new Response(JSON.stringify(body), { status })
  })
})
afterEach(() => vi.unstubAllGlobals())

function open(path: string, status = 'FIELD_PENDING', extra = {}) {
  const c = { ...base, case_status: status, ...extra }
  replies['/api/cases'] ??= [200, [c]]
  replies['/api/cases/LOAN-1'] ??= [200, c]
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }))
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

it('puts cases that need a person first and links to the task', async () => {
  open('/')
  const board = await screen.findByRole('region', { name: '1 case needs a person' })
  expect(within(board).getByRole('link', { name: /Review visit/ })).toHaveAttribute(
    'href',
    '/cases/LOAN-1/approve',
  )
})

it('filters the board and the table when a stop is chosen', async () => {
  const user = open('/')
  await user.click(await screen.findByRole('button', { name: /Mandate repair/ }))
  expect(await screen.findByText('No case matches')).toBeVisible()
  expect(screen.getByText(/No case at mandate repair needs a person/)).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(await screen.findByRole('table')).toBeVisible()
})

it('keeps every typed letter in the search box', async () => {
  const user = open('/')
  const box = await screen.findByRole('searchbox')
  await user.type(box, 'rajan kri')
  expect(box).toHaveValue('rajan kri')
  expect(screen.getByRole('table')).toBeVisible()
})

it('shows a failed load instead of an empty list', async () => {
  replies['/api/cases'] = [500, { detail: 'Database is down' }]
  open('/')
  expect(await screen.findByText('Database is down', {}, { timeout: 4000 })).toBeVisible()
  expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled()
})

it('says who is contacted, then approves', async () => {
  replies['/api/cases/LOAN-1/approve-field'] = [200, { success: true }]
  const user = open('/cases/LOAN-1/approve')
  await user.click(await screen.findByRole('button', { name: 'Approve visit' }))
  const dialog = await screen.findByRole('alertdialog')
  expect(dialog).toHaveTextContent('+91 00000 00001')
  expect(sent).toEqual([])
  await user.click(within(dialog).getByRole('button', { name: 'Approve and send' }))
  await waitFor(() => expect(sent).toEqual([{ path: '/api/cases/LOAN-1/approve-field', body: {} }]))
})

it('needs a reason before it holds a visit', async () => {
  replies['/api/cases/LOAN-1/hold-field'] = [200, { success: true }]
  const user = open('/cases/LOAN-1/approve')
  await user.click(await screen.findByRole('button', { name: 'Hold visit' }))
  const dialog = await screen.findByRole('alertdialog')
  await user.click(within(dialog).getByRole('button', { name: 'Hold visit' }))
  expect(await within(dialog).findByText('Write a short reason.')).toBeVisible()
  expect(sent).toEqual([])
  await user.type(within(dialog).getByRole('textbox'), 'Customer travelling')
  await user.click(within(dialog).getByRole('button', { name: 'Hold visit' }))
  await waitFor(() => expect(sent[0]?.body).toEqual({ reason: 'Customer travelling' }))
})

it('only quotes the customer when the text is a transcript', async () => {
  open('/cases/LOAN-1', 'FIELD_PENDING', { voice_call_summary: 'Lost job, will pay cash' })
  expect(await screen.findByText('Call summary:')).toBeVisible()
  expect(screen.queryByText('Customer, on the call')).toBeNull()
})

it('moves focus to the new step after an action', async () => {
  const user = open('/cases/LOAN-1', 'FIELD_DISPATCHED')
  await user.click(await screen.findByRole('button', { name: 'Confirm cash collected' }))
  replies['/api/cases/LOAN-1/record-collection'] = [200, { success: true }]
  replies['/api/cases/LOAN-1'] = [200, { ...base, case_status: 'COLLECTED' }]
  await user.click(await screen.findByRole('button', { name: 'Yes, cash collected' }))
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Reviewing the case' })).toHaveFocus())
})

it('keeps the dialog open with the reason when a workflow fails', async () => {
  replies['/api/cases/LOAN-1/record-collection'] = [
    502,
    { detail: 'The workflow stopped with an error (500).' },
  ]
  const user = open('/cases/LOAN-1', 'FIELD_DISPATCHED')
  await user.click(await screen.findByRole('button', { name: 'Confirm cash collected' }))
  await user.click(await screen.findByRole('button', { name: 'Yes, cash collected' }))
  expect(await within(screen.getByRole('alertdialog')).findByRole('alert')).toHaveTextContent(
    'workflow stopped',
  )
})

it('still shows the error when the failed workflow had already moved the case', async () => {
  replies['/api/cases/LOAN-1/record-collection'] = [
    502,
    { detail: 'The workflow stopped with an error (500).' },
  ]
  const user = open('/cases/LOAN-1', 'FIELD_DISPATCHED')
  await user.click(await screen.findByRole('button', { name: 'Confirm cash collected' }))
  replies['/api/cases/LOAN-1'] = [200, { ...base, case_status: 'COLLECTED' }]
  await user.click(await screen.findByRole('button', { name: 'Yes, cash collected' }))
  expect(await screen.findByRole('heading', { name: 'Reviewing the case' })).toBeVisible()
  expect(screen.queryByRole('alertdialog')).toBeNull()
  expect(screen.getByRole('alert')).toHaveTextContent('workflow stopped')
})

it('empties the search box when the filter is cleared by a link', async () => {
  const user = open('/')
  await user.type(await screen.findByRole('searchbox'), 'zzz')
  expect(await screen.findByText('No case matches')).toBeVisible()
  await user.click(screen.getByRole('link', { name: 'Cases' }))
  await waitFor(() => expect(screen.getByRole('searchbox')).toHaveValue(''))
  expect(screen.getByRole('table')).toBeVisible()
})

it('reports a failed debit as failed', async () => {
  replies['/api/cases/LOAN-1/record-debit'] = [200, { success: true }]
  const user = open('/cases/LOAN-1', 'NEXT_CYCLE')
  await user.click(await screen.findByRole('button', { name: 'Debit failed' }))
  await user.click(await screen.findByRole('button', { name: 'Yes, set up again' }))
  await waitFor(() => expect(sent[0]?.body).toEqual({ cleared: false }))
})

it('checks the mandate form before submitting', async () => {
  const user = open('/cases/LOAN-1/tele', 'REHAB_ALLOCATED')
  await user.type(await screen.findByLabelText('Last 4 digits of the account'), '12ab')
  await user.click(screen.getByRole('button', { name: 'Submit mandate' }))
  expect(await screen.findByText('Enter the last 4 digits of the account.')).toBeVisible()
  expect(screen.getByText('Choose the bank for the new mandate.')).toBeVisible()
  expect(sent).toEqual([])
})

it('explains a missing case', async () => {
  replies['/api/cases/LOAN-1'] = [404, { detail: 'Case not found' }]
  open('/cases/LOAN-1')
  expect(await screen.findByRole('heading', { name: 'No case with this loan ID' })).toBeVisible()
})

it('never offers an approval for a case that has moved on', async () => {
  open('/cases/LOAN-1/approve', 'COLLECTED')
  expect(await screen.findByText('No visit to approve')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Approve visit' })).toBeNull()
})

it('asks for a sign-in, then opens the page the link was for', async () => {
  replies['/api/me'] = [401, { detail: 'Sign in to continue.' }]
  replies['/api/login'] = [401, { detail: 'The username or password is wrong.' }]
  const user = open('/cases/LOAN-1/approve')
  await user.click(await screen.findByRole('button', { name: 'Sign in' }))
  expect(await screen.findByText('Enter your username.')).toBeVisible()
  expect(sent).toEqual([])
  await user.type(screen.getByLabelText('Username'), 'vikram')
  await user.type(screen.getByLabelText('Password'), 'wrong')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByText('The username or password is wrong.')).toBeVisible()
  replies['/api/login'] = [200, staff('supervisor')]
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByRole('button', { name: 'Approve visit' })).toBeVisible()
})

it('returns to the sign-in page when the session ends', async () => {
  replies['/api/cases'] = [401, { detail: 'Sign in to continue.' }]
  open('/')
  expect(await screen.findByLabelText('Password')).toBeVisible()
})

it('signs out', async () => {
  replies['/api/logout'] = [200, { success: true }]
  const user = open('/')
  expect(await screen.findByText(/Vikram, admin/)).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Sign out' }))
  expect(await screen.findByLabelText('Password')).toBeVisible()
  expect(screen.queryByText('Rajan Krishnan')).toBeNull()
})

it('shows a step but no buttons to a role that may not take it', async () => {
  replies['/api/me'] = [200, staff('tele_caller')]
  open('/cases/LOAN-1/approve')
  expect(await screen.findByText(/This step needs a supervisor/)).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Approve visit' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Hold visit' })).toBeNull()
})
