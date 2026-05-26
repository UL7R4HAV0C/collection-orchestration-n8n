export type CaseStatus =
  | 'PRE_DUE'
  | 'BOUNCED'
  | 'REASON_DISCOVERED'
  | 'OCR_CONFIRMED'
  | 'FIELD_PENDING'
  | 'FIELD_DISPATCHED'
  | 'COLLECTED'
  | 'REHAB_ALLOCATED'
  | 'NACH_REREGISTERED'
  | 'NEXT_CYCLE'
  | 'CLOSED'

export type RiskPriority = 'HIGH' | 'NORMAL'
export type NodeStatus = 'ok' | 'error' | 'not_run'

export interface CaseSummary {
  loan_id: string
  customer_name: string | null
  customer_phone: string | null
  emi_amount: number | null
  case_status: CaseStatus
  risk_priority: RiskPriority
  bounce_date: string | null
  days_since_bounce: number | null
  created_at: string
  updated_at: string
}

export interface CaseFull extends CaseSummary {
  id: string
  customer_whatsapp: string | null
  emi_due_date: string | null
  current_phase: number
  nach_return_code: string | null
  delinquency_flag: boolean
  reason_code: string | null
  voice_call_summary: string | null
  voice_recording_s3_url: string | null
  voice_reason_confidence: string | null
  voice_reason_explanation: string | null
  payment_link_url: string | null
  payment_link_expiry: string | null
  ocr_extracted_text: string | null
  ocr_bank_detected: string | null
  ocr_classification: string | null
  ocr_confidence: number | null
  ocr_screenshot_s3_url: string | null
  field_agent_name: string | null
  field_agent_distance_km: number | null
  field_slot_time: string | null
  supervisor_approved_by: string | null
  supervisor_approved_at: string | null
  supervisor_resume_token: string | null
  field_status: string | null
  field_collected_at: string | null
  field_receipt_number: string | null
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

export interface Metrics {
  total: number
  by_status: Partial<Record<CaseStatus, number>>
  high_risk: number
  closed_this_week: number
}

export interface ActivityEvent {
  loan_id: string
  event: string
  timestamp: string
}

export interface ExecutionNode {
  name: string
  status: NodeStatus
  error: string | null
}

export interface Execution {
  execution_id: number
  workflow_name: string
  status: string
  started_at: string | null
  duration_ms: number | null
  nodes: ExecutionNode[]
}

export interface ExecutionSummary {
  id: number
  workflow_name: string
  status: string
  started_at: string | null
  stopped_at: string | null
}
