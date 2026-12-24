import { ArrowRight } from '@phosphor-icons/react'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'
import type { CaseAction } from '../api/queries'
import { useUser } from '../api/session'
import type { CaseFull, CaseStatus } from '../domain/case'
import { day, money, phone } from '../domain/format'
import { needsPerson, TASKS } from '../domain/journey'
import { can } from '../domain/roles'
import { ConfirmAction } from './ConfirmAction'
import { RoleNote } from './RoleNote'
import { Select } from './Select'

const RETURN_CODES = [
  { value: 'INSUFFICIENT_FUNDS', label: 'Insufficient funds' },
  { value: 'ACCOUNT_FROZEN', label: 'Account frozen' },
  { value: 'ACCOUNT_CLOSED', label: 'Account closed' },
]

const AUTOMATIC: Partial<Record<CaseStatus, [title: string, text: string]>> = {
  BOUNCED: [
    'Contacting the customer',
    'A payment link goes out first. If it is not paid, the voice bot calls to ask why.',
  ],
  REASON_DISCOVERED: [
    'Waiting for the bank message',
    'The customer can send a WhatsApp screenshot of what their bank told them.',
  ],
  OCR_CONFIRMED: ['Choosing a field agent', 'The case will then come to a supervisor for approval.'],
  COLLECTED: ['Reviewing the case', 'The money is in. The next step is choosing how to repair the mandate.'],
}

/** The action that decides who may take the step at each status. */
const STEP_ACTION: Partial<Record<CaseStatus, CaseAction>> = {
  FIELD_PENDING: 'approve-field',
  FIELD_DISPATCHED: 'record-collection',
  REHAB_ALLOCATED: 'submit-emandate',
  NEXT_CYCLE: 'record-debit',
}

export function NextStep({ c }: { c: CaseFull }) {
  const status = c.case_status
  const params = { loanId: c.loan_id }
  const [code, setCode] = useState('INSUFFICIENT_FUNDS')
  const [reminded, setReminded] = useState(false)
  const user = useUser()

  if (status === 'CLOSED') {
    return (
      <section className="panel next">
        <h2 id="next-step" tabIndex={-1}>
          Closed
        </h2>
        <p>The next debit cleared, and the case was closed on {day(c.case_closed_at)}.</p>
      </section>
    )
  }

  if (status === 'PRE_DUE') {
    return (
      <section className="panel next">
        <h2 id="next-step" tabIndex={-1}>
          Nothing to do yet
        </h2>
        <p>
          The EMI of {money(c.emi_amount)} has the due date {day(c.emi_due_date)}.
          {can(user, 'trigger-bounce') && ' To see what happens when a payment fails, simulate a bounce.'}
        </p>
        <div className="stack" hidden={!can(user, 'trigger-bounce')}>
          <div className="field">
            <label htmlFor="return-code">Return code from the bank</label>
            <Select id="return-code" value={code} options={RETURN_CODES} onChange={setCode} />
          </div>
          <ConfirmAction
            loanId={c.loan_id}
            action="trigger-bounce"
            body={{ return_code: code }}
            quiet
            trigger="Simulate a bounce"
            title="Simulate a bounce for this loan?"
            confirm="Simulate bounce"
          >
            <p>
              This runs the real workflow. {c.customer_name ?? 'The customer'} gets an SMS, and possibly a
              call, on <b>{phone(c.customer_phone)}</b>.
            </p>
          </ConfirmAction>
        </div>
      </section>
    )
  }

  if (!needsPerson(status)) {
    const [title, text] = AUTOMATIC[status] ?? [
      'Mandate submitted',
      'The new account is recorded. The next debit will show whether it works.',
    ]
    return (
      <section className="panel next">
        <h2 id="next-step" tabIndex={-1}>
          {title}
        </h2>
        <p>{text}</p>
      </section>
    )
  }

  const action = STEP_ACTION[status]
  const held = status === 'FIELD_PENDING' && c.field_status === 'ON_HOLD'
  return (
    <section className="board next">
      <h2 id="next-step" tabIndex={-1}>
        {held ? 'Visit on hold' : TASKS[status]?.title}
      </h2>
      {status === 'FIELD_PENDING' && (
        <>
          <p>
            {held
              ? 'No agent will go until someone approves the visit.'
              : `${c.field_agent_name ?? 'An agent'} can collect ${money(c.emi_amount)} in cash.`}
          </p>
          <div className="stack">
            <Link to="/cases/$loanId/approve" params={params} className="button">
              Review the visit <ArrowRight size={18} weight="bold" aria-hidden />
            </Link>
          </div>
        </>
      )}
      {status === 'FIELD_DISPATCHED' && (
        <>
          <p>
            {c.field_agent_name ?? 'The agent'} is collecting {money(c.emi_amount)}. Confirm only when the
            cash is in hand.
          </p>
          <div className="stack">
            <ConfirmAction
              loanId={c.loan_id}
              action="record-collection"
              trigger="Confirm cash collected"
              title={`Is ${money(c.emi_amount)} in hand?`}
              confirm="Yes, cash collected"
            >
              <p>
                This issues a receipt and sends it by WhatsApp to{' '}
                <b>{phone(c.customer_whatsapp ?? c.customer_phone)}</b>. It cannot be undone here.
              </p>
            </ConfirmAction>
          </div>
        </>
      )}
      {status === 'REHAB_ALLOCATED' && (
        <>
          <p>The old mandate will fail again. Agree a new account with the customer.</p>
          <div className="stack">
            <Link to="/cases/$loanId/tele" params={params} className="button">
              Set up the mandate <ArrowRight size={18} weight="bold" aria-hidden />
            </Link>
          </div>
        </>
      )}
      {status === 'NEXT_CYCLE' && (
        <>
          <p>
            {c.next_cycle_due_date
              ? `The next debit is on ${day(c.next_cycle_due_date)}.`
              : 'The next debit date is not recorded.'}{' '}
            Record what the bank reports.
          </p>
          <div className="stack">
            <ConfirmAction
              loanId={c.loan_id}
              action="record-debit"
              body={{ cleared: true }}
              trigger="Debit cleared"
              title="Did the debit clear?"
              confirm="Yes, close the case"
            >
              <p>This closes the case. The customer is not contacted.</p>
            </ConfirmAction>
            <ConfirmAction
              loanId={c.loan_id}
              action="record-debit"
              body={{ cleared: false }}
              quiet
              trigger="Debit failed"
              title="Did the debit fail?"
              confirm="Yes, set up again"
            >
              <p>
                The case goes back to mandate repair so a new account can be agreed. The customer is not
                contacted.
              </p>
            </ConfirmAction>
            <ConfirmAction
              loanId={c.loan_id}
              action="trigger-next-cycle"
              quiet
              disabled={reminded}
              onDone={() => setReminded(true)}
              trigger={reminded ? 'Reminder requested' : 'Send a reminder'}
              title="Remind the customer?"
              confirm="Send reminder"
            >
              <p>
                {c.customer_name ?? 'The customer'} gets a WhatsApp message about the next debit on{' '}
                <b>{phone(c.customer_whatsapp ?? c.customer_phone)}</b>.
              </p>
            </ConfirmAction>
          </div>
        </>
      )}
      {action && !can(user, action) && <RoleNote action={action} />}
    </section>
  )
}
