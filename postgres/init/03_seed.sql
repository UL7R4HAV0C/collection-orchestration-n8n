-- Seed: Prem Kumar's loan (the demo scenario)
INSERT INTO loan_accounts
  (loan_id, customer_name, customer_phone, customer_whatsapp,
   emi_amount, emi_due_date, nach_bank, nach_account_last4)
VALUES
  ('LOAN-PK-2024-001', 'Prem Kumar', '+919876543210', '+919876543210',
   12400.00, '2024-01-15', 'HDFC', '1234')
ON CONFLICT (loan_id) DO NOTHING;

-- Seed: Field agent Ramesh (2.3 km from Prem's address — hardcoded for demo)
-- lat/lng below are example Bengaluru coordinates; update to match Prem's CRM address
INSERT INTO field_agents (name, lat, lng, available)
VALUES ('Ramesh', 12.9716, 77.5946, true)
ON CONFLICT (name) DO UPDATE SET available = TRUE;
