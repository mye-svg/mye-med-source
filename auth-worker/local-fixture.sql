-- LOCAL TEST FIXTURE — NOT A MIGRATION.
-- Built from the queries in auth-worker/worker.mjs. It is not a reference and must never be
-- run against the live database or any real database. IF NOT EXISTS only: no DROP, no data.
--
-- Columns marked UNCONFIRMED were not proven by a query in the code; they are the minimum
-- that lets the local run start, and a wrong guess here shows up as a loud SQL error.

CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL,            -- UNCONFIRMED: UNIQUE(email) is likely but not proven by code
  name TEXT,
  provider TEXT,
  google_sub TEXT,
  created_at INTEGER,
  last_seen INTEGER,
  app_version TEXT,
  locale TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,            -- sha256(token), never the token
  user_id TEXT NOT NULL,
  created_at INTEGER,
  expires_at INTEGER,
  device TEXT
);

CREATE TABLE IF NOT EXISTS otps (
  email TEXT PRIMARY KEY,         -- ON CONFLICT(email) in the code proves this is the key
  code_hash TEXT,
  expires_at INTEGER,
  attempts INTEGER
);

CREATE TABLE IF NOT EXISTS pay_kv (
  k TEXT PRIMARY KEY,
  v TEXT,
  exp INTEGER
);

CREATE TABLE IF NOT EXISTS relay (
  n TEXT PRIMARY KEY,
  j TEXT,
  exp INTEGER
);

CREATE TABLE IF NOT EXISTS rl (
  k TEXT,
  t INTEGER
);

CREATE TABLE IF NOT EXISTS sync (
  user_id TEXT PRIMARY KEY,       -- UNCONFIRMED shape: only "FROM sync WHERE user_id=" is proven
  j TEXT,
  ts INTEGER
);
