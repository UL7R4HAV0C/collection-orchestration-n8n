import { CheckCircle, Phone } from '@phosphor-icons/react'
import { getRouteApi } from '@tanstack/react-router'
import { useState } from 'react'
import { CaseFrame } from '../components/CaseFrame'
import { ConfirmAction } from '../components/ConfirmAction'
import { MandateRepair, WhyItFailed } from '../components/Evidence'
import { Select } from '../components/Select'
import { Problem } from '../components/States'
import { nameProblem, useStaffName } from '../components/useStaffName'
import type { CaseFull } from '../domain/case'
import { phone } from '../domain/format'
import { STATUS_LABEL } from '../domain/journey'

const route = getRouteApi('/cases/$loanId/tele')
const options = (values: string[]) => values.map((value) => ({ value, label: value }))
const BANKS = options(['ICICI', 'HDFC', 'SBI', 'Axis', 'Kotak', 'Yes Bank', 'PNB', 'Other'])
const TYPES = options(['E-mandate (net banking)', 'E-mandate (debit card)', 'Physical NACH', 'UPI Autopay'])

export function MandatePage() {
  const { loanId } = route.useParams()
  return (
    <CaseFrame loanId={loanId} backToCase heading="Set up mandate">
      {(c) => (
        <div className="focus-page">
          <div className="panel evidence">
            <MandateRepair c={c} />
            <WhyItFailed c={c} />
          </div>
          <div className="decide">
            {c.case_status === 'REHAB_ALLOCATED' ? <MandateForm c={c} /> : <Settled c={c} />}
          </div>
        </div>
      )}
    </CaseFrame>
  )
}

function Settled({ c }: { c: CaseFull }) {
  return (
    <section className="panel stack">
      <h2 id="next-step" tabIndex={-1}>
        {c.new_nach_bank ? 'Mandate submitted' : 'No mandate needed yet'}
      </h2>
      {c.new_nach_bank ? (
        <p className="note" role="status">
          <CheckCircle size={22} weight="fill" aria-hidden />
          <span>
            {c.new_nach_bank} account ending {c.new_nach_account_last4}, {c.new_nach_mandate_type}.
          </span>
        </p>
      ) : (
        <p>
          This case is at "{STATUS_LABEL[c.case_status]}". A new mandate comes after the money is collected.
        </p>
      )}
    </section>
  )
}

function MandateForm({ c }: { c: CaseFull }) {
  const [name, setName] = useStaffName()
  const [bank, setBank] = useState('')
  const [type, setType] = useState('E-mandate (net banking)')
  const [digits, setDigits] = useState('')
  const [checked, setChecked] = useState(false)
  const [called, setCalled] = useState(false)
  const customer = c.customer_name ?? 'the customer'

  const problems = {
    bank: bank ? null : 'Choose the bank for the new mandate.',
    digits: /^\d{4}$/.test(digits) ? null : 'Enter the last 4 digits of the account.',
    name: nameProblem(name),
  }
  const ready = () => {
    setChecked(true)
    const first = problems.bank ? 'bank' : problems.digits ? 'digits' : problems.name ? 'caller' : null
    if (first) document.getElementById(first)?.focus()
    return !first
  }

  return (
    <section className="board stack">
      <h2>Agree a new account</h2>
      <ConfirmAction
        loanId={c.loan_id}
        action="call-customer"
        quiet
        onDone={() => setCalled(true)}
        trigger={
          <>
            <Phone size={20} weight="bold" aria-hidden /> {called ? 'Call again' : `Call ${customer}`}
          </>
        }
        title={`Call ${customer}?`}
        confirm="Call now"
      >
        <p>
          This rings <b>{phone(c.customer_phone)}</b> straight away. If your team's phone is set up, the
          customer is connected to it. Otherwise they hear a short message.
        </p>
      </ConfirmAction>
      {called && <p role="status">The phone service accepted the call.</p>}
      <div className="field">
        <label htmlFor="bank">New bank</label>
        <Select
          id="bank"
          value={bank}
          placeholder="Choose a bank"
          invalid={checked && !!problems.bank}
          describedBy="bank-problem"
          options={BANKS}
          onChange={setBank}
        />
        <Problem id="bank-problem">{checked && problems.bank}</Problem>
      </div>
      <div className="field">
        <label htmlFor="digits">Last 4 digits of the account</label>
        <input
          id="digits"
          className="input"
          inputMode="numeric"
          autoComplete="off"
          value={digits}
          aria-invalid={checked && !!problems.digits}
          aria-describedby="digits-problem"
          onChange={(event) => setDigits(event.target.value.replace(/\D/g, '').slice(0, 4))}
        />
        <Problem id="digits-problem">{checked && problems.digits}</Problem>
      </div>
      <div className="field">
        <label htmlFor="type">Mandate type</label>
        <Select id="type" value={type} options={TYPES} onChange={setType} />
      </div>
      <div className="field">
        <label htmlFor="caller">Your name</label>
        <input
          id="caller"
          className="input"
          autoComplete="name"
          value={name}
          aria-invalid={checked && !!problems.name}
          aria-describedby="caller-problem"
          onChange={(event) => setName(event.target.value)}
        />
        <Problem id="caller-problem">{checked && problems.name}</Problem>
      </div>
      <ConfirmAction
        loanId={c.loan_id}
        action="submit-emandate"
        body={{ new_bank: bank, account_last4: digits, mandate_type: type, tele_caller_name: name.trim() }}
        onOpen={ready}
        trigger="Submit mandate"
        title="Submit this mandate?"
        confirm="Submit mandate"
      >
        <p>
          {bank} account ending <b>{digits}</b>, {type}. This records the details for the next debit. The
          customer is not contacted.
        </p>
      </ConfirmAction>
    </section>
  )
}
