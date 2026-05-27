import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Button, Alert } from '@heroui/react'
import { Shell } from '../components/layout/Shell'
import { useCase } from '../hooks/useCase'
import { apiFetch } from '../lib/api'

const BANKS = ['ICICI', 'HDFC', 'SBI', 'Axis', 'Kotak', 'Yes Bank', 'PNB', 'Other']
const MANDATE_TYPES = ['E-mandate (net banking)', 'E-mandate (debit card)', 'Physical NACH', 'UPI Autopay']

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="text-xs text-muted mb-1 block">{label}</label>
      {children}
    </div>
  )
}

export function TeleCaller() {
  const { loanId } = useParams<{ loanId: string }>()
  const { data: c } = useCase(loanId!)
  const [form, setForm] = useState({ new_bank: 'ICICI', account_last4: '', mandate_type: MANDATE_TYPES[0], tele_caller_name: 'Anjali' })
  const [loading, setLoading] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [callState, setCallState] = useState<'idle' | 'calling' | 'called' | 'error'>('idle')
  const [callError, setCallError] = useState<string | null>(null)

  const alreadySubmitted = !!c?.new_nach_bank

  async function handleCall() {
    setCallState('calling')
    setCallError(null)
    try {
      await apiFetch(`/api/cases/${loanId}/call-customer`, { method: 'POST' })
      setCallState('called')
    } catch (e) {
      setCallState('error')
      setCallError(e instanceof Error ? e.message : 'Call failed')
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!form.account_last4) { setError('Account last 4 digits required'); return }
    setLoading(true); setError(null)
    try {
      await apiFetch(`/api/cases/${loanId}/submit-emandate`, { method: 'POST', body: JSON.stringify(form) })
      setSubmitted(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed')
    } finally { setLoading(false) }
  }

  if (!c) return <Shell hideNav><p className="text-sm text-muted text-center mt-20">Loading…</p></Shell>

  const inputCls = "w-full bg-field border border-border rounded-lg px-3 py-2 text-sm text-foreground focus:outline-none focus:border-accent"

  return (
    <Shell hideNav>
      <div className="max-w-lg mx-auto mt-12">
        <div className="bg-surface rounded-xl border border-border p-8 space-y-5" style={{ boxShadow: 'var(--shadow-surface)' }}>
          <div>
            <div className="w-10 h-[3px] rounded-full bg-accent mb-4" />
            <h1 className="text-base font-semibold text-foreground">Tele-caller Dashboard</h1>
            <p className="text-xs text-muted mt-0.5">{loanId} · {c.customer_name}</p>
          </div>

          {c.ai_case_summary && (
            <div className="bg-accent-soft rounded-lg p-4 border border-accent/20">
              <p className="text-[10px] font-semibold text-accent uppercase tracking-widest mb-2">AI Brief</p>
              <p className="text-sm text-foreground leading-relaxed">{c.ai_case_summary}</p>
            </div>
          )}

          <div className="border-t border-border pt-4">
            <div className="mb-5 pb-5 border-b border-border">
              <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-3">Step 1 — Call Customer</p>
              <Button
                onPress={handleCall}
                isLoading={callState === 'calling'}
                isDisabled={callState === 'called'}
                variant="bordered"
                size="sm"
                className="border-accent text-accent w-full"
              >
                {callState === 'called' ? 'Call Initiated ✓' : 'Call Customer'}
              </Button>
              {callState === 'error' && <p className="text-xs text-danger mt-2">{callError}</p>}
            </div>
            {alreadySubmitted || submitted ? (
              <div className="space-y-4">
                <Alert status="success">
                  <Alert.Indicator />
                  <Alert.Content>
                    <Alert.Title>E-mandate submitted successfully</Alert.Title>
                  </Alert.Content>
                </Alert>
                <div className="space-y-2 text-sm">
                  {[
                    ['Bank', c.new_nach_bank],
                    ['Account', `****${c.new_nach_account_last4}`],
                    ['Mandate Type', c.new_nach_mandate_type],
                  ].map(([label, val]) => (
                    <div key={label} className="flex justify-between">
                      <span className="text-muted">{label}</span>
                      <span className="font-medium text-foreground">{val}</span>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-4">
                <p className="text-[10px] font-semibold text-muted uppercase tracking-widest">E-Mandate Submission</p>
                <Field label="New Bank">
                  <select value={form.new_bank} onChange={e => setForm(f => ({ ...f, new_bank: e.target.value }))} className={inputCls}>
                    {BANKS.map(b => <option key={b}>{b}</option>)}
                  </select>
                </Field>
                <Field label="Account Last 4 Digits">
                  <input
                    value={form.account_last4}
                    onChange={e => setForm(f => ({ ...f, account_last4: e.target.value.replace(/\D/g, '').slice(0, 4) }))}
                    placeholder="4721" maxLength={4} className={inputCls}
                  />
                </Field>
                <Field label="Mandate Type">
                  <select value={form.mandate_type} onChange={e => setForm(f => ({ ...f, mandate_type: e.target.value }))} className={inputCls}>
                    {MANDATE_TYPES.map(t => <option key={t}>{t}</option>)}
                  </select>
                </Field>
                <Field label="Your Name">
                  <input value={form.tele_caller_name} onChange={e => setForm(f => ({ ...f, tele_caller_name: e.target.value }))} className={inputCls} />
                </Field>
                {error && <p className="text-xs text-danger">{error}</p>}
                <Button type="submit" variant="primary" className="w-full" isLoading={loading}>
                  Submit E-Mandate
                </Button>
              </form>
            )}
          </div>
        </div>
      </div>
    </Shell>
  )
}
