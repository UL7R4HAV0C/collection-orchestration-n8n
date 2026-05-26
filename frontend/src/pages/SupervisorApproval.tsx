import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { ConfidenceBar } from '../components/ConfidenceBar'
import { useCase } from '../hooks/useCase'
import { apiFetch } from '../lib/api'

export function SupervisorApproval() {
  const { loanId } = useParams<{ loanId: string }>()
  const { data: c } = useCase(loanId!)
  const [supervisor, setSupervisor] = useState('Vikram')
  const [loading, setLoading] = useState(false)
  const [approved, setApproved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const alreadyApproved = !!c?.supervisor_approved_by

  async function handleApprove() {
    setLoading(true)
    setError(null)
    try {
      await apiFetch(`/api/cases/${loanId}/approve-field`, {
        method: 'POST',
        body: JSON.stringify({ supervisor }),
      })
      setApproved(true)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed')
    } finally {
      setLoading(false)
    }
  }

  if (!c) {
    return <Shell hideNav><p className="text-sm text-gray-400 text-center mt-20">Loading...</p></Shell>
  }

  return (
    <Shell hideNav>
      <div className="max-w-lg mx-auto mt-12">
        <div className="bg-white border border-gray-200 rounded-lg p-8 space-y-6">
          <div>
            <h1 className="text-base font-semibold text-gray-900">Field Dispatch Approval</h1>
            <p className="text-xs text-gray-400 mt-1">{loanId}</p>
          </div>

          <div className="space-y-2">
            <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">Customer</p>
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-gray-900">{c.customer_name}</span>
              <span className="text-sm text-gray-500">{c.customer_phone}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-gray-600">EMI Amount</span>
              <span className="text-sm font-medium text-gray-900">
                ₹{Number(c.emi_amount).toLocaleString('en-IN')}
              </span>
            </div>
          </div>

          <hr className="border-gray-100" />

          <div className="space-y-3">
            <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">Evidence</p>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">Reason Code</span>
              <span className="font-medium text-gray-900">{c.reason_code ?? '—'}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">OCR Classification</span>
              <span className="font-medium text-gray-900">{c.ocr_classification ?? '—'}</span>
            </div>
            {c.ocr_confidence != null && (
              <div>
                <p className="text-sm text-gray-500 mb-1.5">OCR Confidence</p>
                <ConfidenceBar value={c.ocr_confidence} />
              </div>
            )}
            {c.voice_call_summary && (
              <div>
                <p className="text-sm text-gray-500 mb-1">Voice Summary</p>
                <p className="text-sm text-gray-700 italic bg-gray-50 rounded p-3">
                  "{c.voice_call_summary}"
                </p>
              </div>
            )}
          </div>

          <hr className="border-gray-100" />

          <div className="space-y-2">
            <p className="text-xs font-medium text-gray-500 uppercase tracking-widest">Recommended Agent</p>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">Agent</span>
              <span className="font-medium text-gray-900">
                {c.field_agent_name ?? '—'}
                {c.field_agent_distance_km != null && (
                  <span className="text-gray-400 font-normal"> · {c.field_agent_distance_km} km</span>
                )}
              </span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-500">Collection</span>
              <span className="font-medium text-gray-900">
                Cash · ₹{Number(c.emi_amount).toLocaleString('en-IN')}
              </span>
            </div>
          </div>

          <hr className="border-gray-100" />

          {alreadyApproved || approved ? (
            <div className="flex items-center gap-2 text-green-600">
              <span className="text-lg">✓</span>
              <span className="text-sm font-medium">
                Approved by {c.supervisor_approved_by ?? supervisor}
                {c.supervisor_approved_at && (
                  <span className="text-gray-400 font-normal">
                    {' '}at {new Date(c.supervisor_approved_at).toLocaleTimeString('en-IN')}
                  </span>
                )}
              </span>
            </div>
          ) : (
            <div className="space-y-3">
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Your name</label>
                <input
                  value={supervisor}
                  onChange={e => setSupervisor(e.target.value)}
                  className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:border-indigo-500"
                />
              </div>
              {error && <p className="text-xs text-red-500">{error}</p>}
              <div className="flex gap-3">
                <button
                  onClick={handleApprove}
                  disabled={loading}
                  className="flex-1 px-4 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-md hover:bg-indigo-700 disabled:opacity-50 transition-colors"
                >
                  {loading ? 'Approving…' : '✓ Approve'}
                </button>
                <button className="flex-1 px-4 py-2.5 border border-gray-300 text-gray-600 text-sm font-medium rounded-md hover:bg-gray-50 transition-colors">
                  ✗ Reject
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </Shell>
  )
}
