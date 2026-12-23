import { CheckCircle } from '@phosphor-icons/react'
import { getRouteApi } from '@tanstack/react-router'
import { useState } from 'react'
import { CaseFrame } from '../components/CaseFrame'
import { ConfirmAction } from '../components/ConfirmAction'
import { BankMessage, WhyItFailed } from '../components/Evidence'
import { Facts } from '../components/Facts'
import { Problem } from '../components/States'
import { nameProblem, useStaffName } from '../components/useStaffName'
import type { CaseFull } from '../domain/case'
import { dayTime, money, phone } from '../domain/format'
import { STATUS_LABEL } from '../domain/journey'

const route = getRouteApi('/cases/$loanId/approve')

export function ApprovePage() {
  const { loanId } = route.useParams()
  return (
    <CaseFrame loanId={loanId} backToCase heading="Approve visit">
      {(c) => (
        <div className="focus-page">
          <div className="panel evidence">
            <WhyItFailed c={c} />
            <BankMessage c={c} />
          </div>
          <div className="decide">
            <Decision c={c} />
          </div>
        </div>
      )}
    </CaseFrame>
  )
}

function Decision({ c }: { c: CaseFull }) {
  const [name, setName] = useStaffName()
  const [reason, setReason] = useState('')
  const [checked, setChecked] = useState(false)
  const [reasonChecked, setReasonChecked] = useState(false)
  const problem = nameProblem(name)
  const reasonProblem = reason.trim().length < 3 ? 'Write a short reason.' : null

  if (c.case_status !== 'FIELD_PENDING') {
    return (
      <section className="panel">
        <h2 id="next-step" tabIndex={-1}>
          {c.supervisor_approved_at ? 'Visit approved' : 'No visit to approve'}
        </h2>
        {c.supervisor_approved_at ? (
          <p className="note" role="status">
            <CheckCircle size={22} weight="fill" aria-hidden />
            <span>
              Approved by {c.supervisor_approved_by} on {dayTime(c.supervisor_approved_at)}.
            </span>
          </p>
        ) : (
          <p>This case is at "{STATUS_LABEL[c.case_status]}", so there is no decision to make here.</p>
        )}
      </section>
    )
  }

  const agent = c.field_agent_name ?? 'the agent'
  const ready = () => {
    setChecked(true)
    if (problem) document.getElementById('supervisor')?.focus()
    return !problem
  }

  return (
    <section className="board stack">
      <h2>{c.field_status === 'ON_HOLD' ? 'On hold: send an agent now?' : 'Send a field agent?'}</h2>
      <Facts
        items={[
          ['Agent', c.field_agent_name ?? 'Not chosen'],
          ['Distance', c.field_agent_distance_km != null && `${c.field_agent_distance_km} km`],
          ['Cash to collect', money(c.emi_amount)],
          ['Planned for', c.field_slot_time && dayTime(c.field_slot_time)],
        ]}
      />
      <div className="field">
        <label htmlFor="supervisor">Your name</label>
        <input
          id="supervisor"
          className="input"
          autoComplete="name"
          value={name}
          aria-invalid={checked && !!problem}
          aria-describedby="supervisor-problem"
          onChange={(event) => setName(event.target.value)}
        />
        <Problem id="supervisor-problem">{checked && problem}</Problem>
      </div>
      <div className="actions">
        <ConfirmAction
          loanId={c.loan_id}
          action="approve-field"
          body={{ supervisor: name.trim() }}
          onOpen={ready}
          trigger="Approve visit"
          title={`Send ${agent} to ${c.customer_name ?? 'the customer'}?`}
          confirm="Approve and send"
        >
          <p>
            {agent.charAt(0).toUpperCase() + agent.slice(1)} will be told to collect {money(c.emi_amount)} in
            cash. The customer gets a WhatsApp message on{' '}
            <b>{phone(c.customer_whatsapp ?? c.customer_phone)}</b>.
          </p>
        </ConfirmAction>
        {c.field_status !== 'ON_HOLD' && (
          <ConfirmAction
            loanId={c.loan_id}
            action="hold-field"
            body={{ supervisor: name.trim(), reason: reason.trim() }}
            quiet
            onOpen={ready}
            trigger="Hold visit"
            title="Keep the agent back?"
            confirm="Hold visit"
            canConfirm={() => {
              setReasonChecked(true)
              if (reasonProblem) document.getElementById('reason')?.focus()
              return !reasonProblem
            }}
          >
            <p>Nobody is contacted. The case stays in the approval list, and you can approve it later.</p>
            <div className="field">
              <label htmlFor="reason">Reason (required), kept in the case history</label>
              <textarea
                id="reason"
                className="input"
                rows={3}
                maxLength={300}
                value={reason}
                aria-invalid={reasonChecked && !!reasonProblem}
                aria-describedby="reason-problem"
                onChange={(event) => setReason(event.target.value)}
              />
              <Problem id="reason-problem">{reasonChecked && reasonProblem}</Problem>
            </div>
          </ConfirmAction>
        )}
      </div>
    </section>
  )
}
