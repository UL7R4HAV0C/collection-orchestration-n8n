-- Gap 3: store Razorpay plink_xxx ID for webhook matching
ALTER TABLE case_state
  ADD COLUMN IF NOT EXISTS payment_link_id VARCHAR(100);
