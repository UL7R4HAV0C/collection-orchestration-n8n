import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Chip, Button } from '@heroui/react'
import { apiFetch } from '../lib/api'
import { Shell } from '../components/layout/Shell'
import { StatusBadge } from '../components/StatusBadge'
import { RiskBadge } from '../components/RiskBadge'
import { ConfidenceBar } from '../components/ConfidenceBar'
import { EvidenceCard } from '../components/cards/EvidenceCard'
import { PhaseTimeline } from '../components/PhaseTimeline'
import { WorkflowVisualizer } from '../components/WorkflowVisualizer'
import { useCase } from '../hooks/useCase'

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <span className="text-xs text-muted shrink-0 w-36">{label}</span>
      <span className="text-sm text-foreground text-right font-medium">{value ?? '—'}</span>
    </div>
  )
}

function fmt(n: number | null) {
  if (n == null) return '—'
  return `₹${Number(n).toLocaleString('en-IN')}`
}

function fmtTs(s: string | null) {
  if (!s) return null
  return new Date(s).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
}

function NachCheckButton({ loanId }: { loanId: string }) {
  const [loading, setLoading] = useState(false)
  const [done, setDone] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  async function handleClick() {
    setLoading(true)
    setErr(null)
    try {
      await apiFetch(`/api/cases/${loanId}/trigger-next-cycle`, { method: 'POST' })
      setDone(true)
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mb-4 flex items-center gap-3">
      <Button
        onPress={handleClick}
        isLoading={loading}
        isDisabled={done}
        variant="bordered"
        size="sm"
        className="border-accent text-accent"
      >
        {done ? 'NACH Check Triggered ✓' : 'Trigger NACH Check'}
      </Button>
      {err && <span className="text-xs text-danger">{err}</span>}
    </div>
  )
}

export function CaseDetail() {
  const { loanId } = useParams<{ loanId: string }>()
  const { data: c, lastUpdated } = useCase(loanId!)

  if (!c) return (
    <Shell>
      <p className="text-sm text-muted">Loading…</p>
    </Shell>
  )

  return (
    <Shell lastUpdated={lastUpdated}>
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 mb-5 flex-wrap">
        <Link to="/" className="text-xs text-muted hover:text-accent transition-colors">← Cases</Link>
        <span className="text-border">|</span>
        <span className="text-sm font-semibold text-foreground">{c.customer_name}</span>
        <span className="text-xs font-mono text-muted">{c.loan_id}</span>
        <StatusBadge status={c.case_status} />
        <RiskBadge risk={c.risk_priority} />
      </div>

      {c.case_status === 'NEXT_CYCLE' && (
        <NachCheckButton loanId={c.loan_id} />
      )}

      <div className="grid grid-cols-[280px_1fr] gap-5 mb-5">
        <PhaseTimeline caseData={c} />

        <div className="space-y-4">
          <EvidenceCard title="Loan" accentColor="#6366f1">
            <Row label="Customer" value={c.customer_name} />
            <Row label="Phone" value={c.customer_phone} />
            <Row label="EMI Amount" value={fmt(c.emi_amount)} />
            <Row label="Due Date" value={c.emi_due_date} />
          </EvidenceCard>

          {c.nach_return_code && (
            <EvidenceCard title="Bounce" accentColor="#ef4444">
              <Row label="Return Code" value={c.nach_return_code} />
              <Row label="Bounce Date" value={fmtTs(c.bounce_date)} />
              {c.payment_link_url && (
                <Row label="Payment Link" value={
                  <a href={c.payment_link_url} target="_blank" rel="noreferrer" className="text-accent hover:underline text-sm">
                    Open ↗
                  </a>
                } />
              )}
            </EvidenceCard>
          )}

          {c.reason_code && (
            <EvidenceCard title="Voice Call" accentColor="#f59e0b">
              <Row label="Reason Code" value={c.reason_code} />
              <Row label="Confidence" value={c.voice_reason_confidence} />
              {c.voice_call_summary && (
                <div>
                  <p className="text-xs text-muted mb-1">Transcript</p>
                  <p className="text-sm text-foreground italic">"{c.voice_call_summary}"</p>
                </div>
              )}
              {c.voice_reason_explanation && (
                <div>
                  <p className="text-xs text-muted mb-1">Analysis</p>
                  <p className="text-sm text-foreground">{c.voice_reason_explanation}</p>
                </div>
              )}
            </EvidenceCard>
          )}

          {c.ocr_bank_detected && (
            <EvidenceCard title="OCR Screenshot" accentColor="#10b981">
              <Row label="Bank Detected" value={c.ocr_bank_detected} />
              <Row label="Classification" value={c.ocr_classification} />
              {c.ocr_confidence != null && (
                <div>
                  <p className="text-xs text-muted mb-1.5">Confidence</p>
                  <ConfidenceBar value={c.ocr_confidence} />
                </div>
              )}
              {c.ocr_extracted_text && (
                <div>
                  <p className="text-xs text-muted mb-1">Extracted Text</p>
                  <p className="text-xs text-foreground font-mono bg-background rounded-lg p-2 border border-border leading-relaxed">
                    {c.ocr_extracted_text.slice(0, 300)}{c.ocr_extracted_text.length > 300 ? '…' : ''}
                  </p>
                </div>
              )}
            </EvidenceCard>
          )}

          {c.field_agent_name && (
            <EvidenceCard title="Field Resolution" accentColor="#6366f1">
              <Row label="Agent" value={`${c.field_agent_name} · ${c.field_agent_distance_km ?? '?'} km`} />
              <Row label="Approved By" value={c.supervisor_approved_by} />
              <Row label="Approved At" value={fmtTs(c.supervisor_approved_at)} />
              <Row label="Receipt" value={c.field_receipt_number} />
            </EvidenceCard>
          )}

          {c.ai_resolution_path && (
            <EvidenceCard title="AI Case Analysis" accentColor="#8b5cf6">
              <Row label="Resolution Path" value={
                <Chip size="sm" variant="soft" color="accent">{c.ai_resolution_path}</Chip>
              } />
              {c.ai_case_summary && (
                <div>
                  <p className="text-xs text-muted mb-1">Summary</p>
                  <p className="text-sm text-foreground">{c.ai_case_summary}</p>
                </div>
              )}
            </EvidenceCard>
          )}

          {c.new_nach_bank && (
            <EvidenceCard title="New NACH" accentColor="#10b981">
              <Row label="Bank" value={c.new_nach_bank} />
              <Row label="Account" value={c.new_nach_account_last4 ? `****${c.new_nach_account_last4}` : null} />
              <Row label="Mandate Type" value={c.new_nach_mandate_type} />
              <Row label="Tele-caller" value={c.tele_caller_name} />
            </EvidenceCard>
          )}

          {c.case_closed_at && (
            <EvidenceCard title="Case Closed" accentColor="#10b981">
              <Row label="Closed At" value={fmtTs(c.case_closed_at)} />
              <Row label="NACH Result" value={c.next_cycle_nach_result} />
            </EvidenceCard>
          )}
        </div>
      </div>

      <WorkflowVisualizer loanId={loanId!} />
    </Shell>
  )
}
