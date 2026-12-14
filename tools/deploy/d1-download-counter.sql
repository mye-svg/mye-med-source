-- The download counter, moved from KV to D1 on 14 Dec 2026.
-- KV incremented with a read-then-write, so two downloads landing together could lose one.
-- One statement per key and the three keys in one batch means a download counts once and
-- the three keys move together or not at all. KV stays as the fallback (see functions/dlc.js).
CREATE TABLE IF NOT EXISTS dl_count (
  k TEXT PRIMARY KEY,
  n INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT
);
