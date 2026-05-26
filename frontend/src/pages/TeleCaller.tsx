import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { useCase } from '../hooks/useCase'
import { apiFetch } from '../lib/api'

const BANKS = ['ICICI', 'HDFC', 'SBI', 'Axis', 'Kotak', 'Yes Bank', 'PNB', 'Other']
const MANDATE_TYPES = ['E-mandate (net banking)', 'E-mandate (debit card)', 'Physical NACH', 'UPI Autopay']

export function TeleCaller() {
  const { loanId } = useParams<{ loanId: string }>()
  const { data: c } = useCase(loanId!)
  const [form, setForm] = useState({ new_bank: 'ICICI', account_last4: '', mandate_type: MANDATE_TYPES[0], tele_caller_name: 'Anjali' })
  const [loading, setLoading] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const alreadySubmitted = !!c?.new_nach_bank

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!form.account_last4) { setError('Account last 4 digits required'); return }
    setLoading(true)
    setError(null)
    try {
      await apiFetch(`/api/cases/${loanId}/submit-emandate`, {
        method: 'POST',
        body: JSON.stringify(form),
      })
      setSubmitted(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed')
    } finally {
      setLoading(false)
    }
  }

  if (!c) return <Shell hideNav><p className="text-sm text-gray-400 text-center mt-20">Loading...</p></Shell>

  return (
    <Shell hideNav>
      <div className="max-w-lg mx-auto mt-12">
        <div className="bg-white border border-gray-200 rounded-lg p-8 space-y-6">
          <div>
            <h1 className="text-base font-semibold text-gray-900">Tele-caller Dashboard</h1>
            <p className="text-xs text-gray-400 mt-1">{loanId} · {c.customer_name}</p>
          </div>

          {c.ai_case_summary && (
            <div className="bg-gray-50 border border-gray-200 rounded-lg p-4">
              <p className="text-xs font-medium text-gray-500 uppercase tracking-widest mb-2">AI Brief</p>
              <p className="text-sm text-gray-700 leading-relaxed">{c.ai_case_summary}</p>
            </div>
          )}

          <hr className="border-gray-100" />

          {alreadySubmitted || submitted ? (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-green-600">
                <span className="text-lg">✓</span>
                <span className="text-sm font-medium">E-mandate submitted successfully</span>
              </div>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-500">Bank</span>
                  <span className="font-medium text-gray-900">{c.new_nach_bank}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Account</span>
                  <span className="font-medium text-gray-900">****{c.new_nach_account_last4}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Mandate Type</span>
                  <span className="font-medium text-gray-900">{c.new_nach_mandate_type}</span>
                </div>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">E-Mandate Submission</p>
              <div>
                <label className="text-xs text-gray-500 mb-1 block">New Bank</label>
                <select value={form.new_bank} onChange={e => setForm(f => ({ ...f, new_bank: e.target.value }))}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500">
                  {BANKS.map(b => <option key={b}>{b}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Account Last 4 Digits</label>
                <input value={form.account_last4}
                  onChange={e => setForm(f => ({ ...f, account_last4: e.target.value.replace(/\D/g, '').slice(0, 4) }))}
                  placeholder="4721" maxLength={4}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500" />
              </div>
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Mandate Type</label>
                <select value={form.mandate_type} onChange={e => setForm(f => ({ ...f, mandate_type: e.target.value }))}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500">
                  {MANDATE_TYPES.map(t => <option key={t}>{t}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Your Name</label>
                <input value={form.tele_caller_name} onChange={e => setForm(f => ({ ...f, tele_caller_name: e.target.value }))}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500" />
              </div>
              {error && <p className="text-xs text-red-500">{error}</p>}
              <button type="submit" disabled={loading}
                className="w-full px-4 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-md hover:bg-indigo-700 disabled:opacity-50 transition-colors">
                {loading ? 'Submitting…' : 'Submit E-Mandate'}
              </button>
            </form>
          )}
        </div>
      </div>
    </Shell>
  )
}
