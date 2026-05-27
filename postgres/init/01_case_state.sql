-- Collections Orchestration: core case state table
-- Every sub-workflow reads from and writes to this table.
-- Schema will evolve — add columns via postgres/migrations/ files.

CREATE TABLE IF NOT EXISTS case_state (
  -- IDENTITY
  id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  loan_id                 VARCHAR NOT NULL,
  customer_name           VARCHAR,
  customer_phone          VARCHAR,
  customer_whatsapp       VARCHAR,
  emi_amount              NUMERIC(12,2),
  emi_due_date            DATE,

  -- PHASE TRACKING
  case_status             VARCHAR NOT NULL DEFAULT 'PRE_DUE' CHECK (case_status IN (
                            'PRE_DUE','BOUNCED','REASON_DISCOVERED','OCR_CONFIRMED',
                            'FIELD_PENDING','FIELD_DISPATCHED','COLLECTED',
                            'REHAB_ALLOCATED','NACH_REREGISTERED','NEXT_CYCLE','CLOSED'
                          )),
  current_phase           INT DEFAULT 1 CHECK (current_phase BETWEEN 1 AND 5),
  created_at              TIMESTAMPTZ DEFAULT now(),
  updated_at              TIMESTAMPTZ DEFAULT now(),

  -- BOUNCE DATA (written by wf_bounce_detection)
  nach_return_code        VARCHAR,
  bounce_date             TIMESTAMPTZ,
  risk_priority           VARCHAR DEFAULT 'NORMAL',
  delinquency_flag        BOOLEAN DEFAULT FALSE,

  -- REASON DISCOVERY (written by wf_voice_bot_bounce)
  reason_code             VARCHAR,
  voice_call_summary      TEXT,
  voice_recording_s3_url  VARCHAR,
  voice_reason_confidence VARCHAR,
  voice_reason_explanation TEXT,
  payment_link_url        VARCHAR,
  payment_link_expiry     TIMESTAMPTZ,
  payment_link_id         VARCHAR(100),
  voice_call_attempts     INT DEFAULT 0,

  -- OCR EVIDENCE (written by wf_ocr_screenshot)
  ocr_extracted_text      TEXT,
  ocr_bank_detected       VARCHAR,
  ocr_classification      VARCHAR,
  ocr_confidence          NUMERIC(4,3),
  ocr_screenshot_s3_url   VARCHAR,

  -- FIELD RESOLUTION (written by wf_field_recommend + wf_field_collection)
  field_agent_name        VARCHAR,
  field_agent_distance_km FLOAT,
  field_slot_time         TIMESTAMPTZ,
  supervisor_approved_by  VARCHAR,
  supervisor_approved_at  TIMESTAMPTZ,
  supervisor_resume_token VARCHAR,
  field_status            VARCHAR DEFAULT 'PENDING',
  field_collected_at      TIMESTAMPTZ,
  field_receipt_number    VARCHAR,

  -- NACH REHAB (written by wf_case_analysis + wf_tele_rehab)
  ai_resolution_path      VARCHAR,
  ai_case_summary         TEXT,
  tele_caller_name        VARCHAR,
  new_nach_bank           VARCHAR,
  new_nach_account_last4  VARCHAR,
  new_nach_mandate_type   VARCHAR,
  new_nach_status         VARCHAR,

  -- NEXT CYCLE (written by wf_next_cycle_monitor)
  next_cycle_due_date     DATE,
  next_cycle_commitment   VARCHAR,
  next_cycle_nach_result  VARCHAR DEFAULT 'PENDING',
  case_closed_at          TIMESTAMPTZ
);

-- Orchestrator routes on case_status — keep this fast
CREATE INDEX IF NOT EXISTS idx_case_state_status  ON case_state(case_status);
-- Sub-workflows look up by loan_id from incoming webhook payloads
CREATE INDEX IF NOT EXISTS idx_case_state_loan_id ON case_state(loan_id);

-- Prevent duplicate cases for the same loan+EMI cycle
CREATE UNIQUE INDEX IF NOT EXISTS idx_case_state_loan_due ON case_state(loan_id, emi_due_date);

-- Auto-update updated_at on any row change
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_case_state_updated_at
  BEFORE UPDATE ON case_state
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
