-- Gap 6: track voice call retry count
ALTER TABLE case_state
  ADD COLUMN IF NOT EXISTS voice_call_attempts INT DEFAULT 0;
