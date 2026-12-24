-- Staff login for the dashboard (2026-12-24). Only adds things and can be run more than once.

-- password_hash is scrypt with its own salt (see backend/auth.py). Accounts are managed with backend/manage_users.py.
CREATE TABLE IF NOT EXISTS staff_users (
  id             SERIAL PRIMARY KEY,
  username       VARCHAR(40) NOT NULL UNIQUE,
  name           VARCHAR(60) NOT NULL,
  role           VARCHAR(20) NOT NULL CHECK (role IN ('admin', 'supervisor', 'tele_caller', 'viewer')),
  password_hash  TEXT NOT NULL,
  active         BOOLEAN NOT NULL DEFAULT TRUE,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Only a hash of the cookie is kept, so a copy of this table cannot be used to sign in.
CREATE TABLE IF NOT EXISTS staff_sessions (
  token_hash  CHAR(64) PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES staff_users (id) ON DELETE CASCADE,
  expires_at  TIMESTAMPTZ NOT NULL
);
