-- STUB: loan_accounts — replace with real loan DB / CRM API calls in production
-- Workflows that read this: wf_pre_due_sms, wf_pre_due_voice,
--   wf_bounce_detection, wf_next_cycle_monitor
CREATE TABLE IF NOT EXISTS loan_accounts (
  loan_id             VARCHAR PRIMARY KEY,
  customer_name       VARCHAR NOT NULL,
  customer_phone      VARCHAR NOT NULL,
  customer_whatsapp   VARCHAR,
  emi_amount          NUMERIC(12,2) NOT NULL,
  emi_due_date        DATE NOT NULL,
  nach_bank           VARCHAR,
  nach_account_last4  VARCHAR,
  created_at          TIMESTAMPTZ DEFAULT now()
);

-- STUB: field_agents — replace with field agent mobile app backend API in production
-- Workflows that read this: wf_field_recommend, wf_field_collection
-- field_agent_distance_km is computed manually here;
--   production replacement: Google Maps / AWS Location Distance Matrix API
CREATE TABLE IF NOT EXISTS field_agents (
  agent_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name            VARCHAR NOT NULL,
  lat             FLOAT,
  lng             FLOAT,
  available       BOOLEAN DEFAULT TRUE,
  current_case_id UUID REFERENCES case_state(id),
  created_at      TIMESTAMPTZ DEFAULT now()
);

-- Unique name per agent (demo constraint — enables idempotent seed)
CREATE UNIQUE INDEX IF NOT EXISTS idx_field_agents_name ON field_agents(name);
-- Index for FK lookups: "which agent is on case X?"
CREATE INDEX IF NOT EXISTS idx_field_agents_current_case ON field_agents(current_case_id);
