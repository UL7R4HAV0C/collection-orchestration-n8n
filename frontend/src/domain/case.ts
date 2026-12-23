export const CASE_STATUSES = [
  'PRE_DUE',
  'BOUNCED',
  'REASON_DISCOVERED',
  'OCR_CONFIRMED',
  'FIELD_PENDING',
  'FIELD_DISPATCHED',
  'COLLECTED',
  'REHAB_ALLOCATED',
  'NACH_REREGISTERED',
  'NEXT_CYCLE',
  'CLOSED',
] as const

export type CaseStatus = (typeof CASE_STATUSES)[number]
export type RiskPriority = 'HIGH' | 'NORMAL'

export interface CaseSummary {
  loan_id: string
  customer_name: string | null
  customer_phone: string | null
  emi_amount: number | null
  case_status: CaseStatus
  risk_priority: RiskPriority
  bounce_date: string | null
  days_since_bounce: number | null
  nach_return_code: string | null
  reason_code: string | null
  ocr_classification: string | null
  field_agent_name: string | null
  field_status: string | null
  created_at: string
  updated_at: string
}

export interface CaseFull extends Omit<CaseSummary, 'days_since_bounce'> {
  customer_whatsapp: string | null
  emi_due_date: string | null
  voice_call_summary: string | null
  voice_call_attempts: number | null
  voice_reason_confidence: string | null
  voice_reason_explanation: string | null
  payment_link_url: string | null
  payment_link_expiry: string | null
  ocr_extracted_text: string | null
  ocr_bank_detected: string | null
  ocr_confidence: number | null
  field_agent_distance_km: number | null
  field_slot_time: string | null
  field_collected_at: string | null
  field_receipt_number: string | null
  supervisor_approved_by: string | null
  supervisor_approved_at: string | null
  ai_resolution_path: string | null
  ai_case_summary: string | null
  tele_caller_name: string | null
  new_nach_bank: string | null
  new_nach_account_last4: string | null
  new_nach_mandate_type: string | null
  new_nach_status: string | null
  next_cycle_due_date: string | null
  next_cycle_nach_result: string | null
  case_closed_at: string | null
}

export interface ActivityEvent {
  loan_id: string
  customer_name: string | null
  kind: string
  event: string
  ok: boolean
  timestamp: string
}

export interface RunSummary {
  id: number | string
  workflow_name: string
  status: string
  started_at: string | null
  stopped_at: string | null
}

export interface RunStep {
  name: string
  status: 'ok' | 'error' | 'not_run'
  error: string | null
}

export interface Run {
  execution_id: number | string
  workflow_name: string
  status: string
  started_at: string | null
  duration_ms: number | null
  nodes: RunStep[]
}
