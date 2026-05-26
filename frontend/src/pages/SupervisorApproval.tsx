import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Button, Alert } from '@heroui/react'
import { Shell } from '../components/layout/Shell'
import { ConfidenceBar } from '../components/ConfidenceBar'
import { useCase } from '../hooks/useCase'
import { apiFetch } from '../lib/api'

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 py-1.5">
      <span className="text-xs text-muted shrink-0">{label}</span>
      <span className="text-sm text-foreground font-medium text-right">{value ?? '—'}</span>
    </div>
  )
}

export function SupervisorApproval() {
  const { loanId } = useParams<{ loanId: string }>()
  const { data: c } = useCase(loanId!)
  const [supervisor, setSupervisor] = useState('Vikram')
  const [loading, setLoading] = useState(false)
  const [approved, setApproved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const alreadyApproved = !!c?.supervisor_approved_by

  async function handleApprove() {
    setLoading(true); setError(null)
    try {
      await apiFetch(`/api/cases/${loanId}/approve-field`, { method: 'POST', body: JSON.stringify({ supervisor }) })
      setApproved(true)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed')
    } finally { setLoading(false) }
  }

  if (!c) return <Shell hideNav><p className="text-sm text-muted text-center mt-20">Loading…</p></Shell>

  return (
    <Shell hideNav>
      <div className="max-w-lg mx-auto mt-12">
        <div className="bg-surface rounded-xl border border-border p-8 space-y-5" style={{ boxShadow: 'var(--shadow-surface)' }}>
          <div>
            <div className="w-10 h-[3px] rounded-full bg-accent mb-4" />
            <h1 className="text-base font-semibold text-foreground">Field Dispatch Approval</h1>
            <p className="text-xs text-muted mt-0.5">{loanId}</p>
          </div>

          <div className="space-y-1 pt-1">
            <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-2">Customer</p>
            <Row label="Name" value={c.customer_name} />
            <Row label="Phone" value={c.customer_phone} />
            <Row label="EMI Amount" value={`₹${Number(c.emi_amount).toLocaleString('en-IN')}`} />
          </div>

          <div className="border-t border-border pt-4 space-y-1">
            <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-2">Evidence</p>
            <Row label="Reason Code" value={c.reason_code} />
            <Row label="OCR Classification" value={c.ocr_classification} />
            {c.ocr_confidence != null && (
              <div className="py-1.5">
                <p className="text-xs text-muted mb-1.5">OCR Confidence</p>
                <ConfidenceBar value={c.ocr_confidence} />
              </div>
            )}
            {c.voice_call_summary && (
              <div className="pt-1">
                <p className="text-xs text-muted mb-1">Voice Summary</p>
                <p className="text-sm text-foreground italic bg-background rounded-lg px-3 py-2 border border-border">
                  "{c.voice_call_summary}"
                </p>
              </div>
            )}
          </div>

          <div className="border-t border-border pt-4 space-y-1">
            <p className="text-[10px] font-semibold text-muted uppercase tracking-widest mb-2">Recommended Agent</p>
            <Row label="Agent" value={
              c.field_agent_name
                ? `${c.field_agent_name}${c.field_agent_distance_km != null ? ` · ${c.field_agent_distance_km} km` : ''}`
                : '—'
            } />
            <Row label="Collection" value={`Cash · ₹${Number(c.emi_amount).toLocaleString('en-IN')}`} />
          </div>

          <div className="border-t border-border pt-4">
            {alreadyApproved || approved ? (
              <Alert status="success">
                <Alert.Indicator />
                <Alert.Content>
                  <Alert.Title>Approved by {c.supervisor_approved_by ?? supervisor}</Alert.Title>
                  {c.supervisor_approved_at && (
                    <Alert.Description>
                      At {new Date(c.supervisor_approved_at).toLocaleTimeString('en-IN')}
                    </Alert.Description>
                  )}
                </Alert.Content>
              </Alert>
            ) : (
              <div className="space-y-3">
                <div>
                  <label className="text-xs text-muted mb-1 block">Your name</label>
                  <input
                    value={supervisor}
                    onChange={e => setSupervisor(e.target.value)}
                    className="w-full bg-field border border-border rounded-lg px-3 py-2 text-sm text-foreground focus:outline-none focus:border-accent"
                  />
                </div>
                {error && <p className="text-xs text-danger">{error}</p>}
                <div className="flex gap-3">
                  <Button variant="primary" className="flex-1" onPress={handleApprove} isLoading={loading}>
                    ✓ Approve
                  </Button>
                  <Button variant="tertiary" className="flex-1">✗ Reject</Button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </Shell>
  )
}
