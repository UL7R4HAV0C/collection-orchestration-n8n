-- Workflow repair (2026-12-23): events log for the dashboard + a phone for field agents.
-- Only adds things and can be run more than once.

-- One row per thing that happened to a case. `detail` is one plain sentence for staff
-- and never contains a phone number. `kind` is one of: sms, whatsapp, call, payment_link,
-- payment, field, analysis, mandate, debit.
CREATE TABLE IF NOT EXISTS case_events (
  id          BIGSERIAL PRIMARY KEY,
  loan_id     VARCHAR NOT NULL,
  kind        VARCHAR NOT NULL,
  detail      TEXT,
  ok          BOOLEAN NOT NULL DEFAULT TRUE,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_case_events_loan_created
  ON case_events (loan_id, created_at);

-- Staff messages go to field_agents.phone (or FIELD_AGENT_PHONE). Never to the customer.
ALTER TABLE field_agents
  ADD COLUMN IF NOT EXISTS phone VARCHAR;
