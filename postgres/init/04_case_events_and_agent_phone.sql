-- Fresh databases: everything that migrations/ added after the base tables.
--
--   001_add_payment_link_id.sql         already part of 01_case_state.sql (payment_link_id)
--   002_add_voice_call_attempts.sql     already part of 01_case_state.sql (voice_call_attempts)
--   003_case_events_and_agent_phone.sql repeated below (it is idempotent)
--
-- Keep this file in step with the migrations: a new migration is added here as well.

ALTER TABLE case_state ADD COLUMN IF NOT EXISTS payment_link_id    VARCHAR(100);   -- 001
ALTER TABLE case_state ADD COLUMN IF NOT EXISTS voice_call_attempts INT DEFAULT 0; -- 002

-- 003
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

ALTER TABLE field_agents
  ADD COLUMN IF NOT EXISTS phone VARCHAR;
