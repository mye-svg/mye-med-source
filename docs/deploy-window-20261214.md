# The deploy window after the 14 Dec Pages Functions outage

Everything below happens in one window, once /apk stops answering the static 404 and
/pf/ serves again. Nothing here runs before that.

## What ships

1. Pharm ch1 + ch2 and their books.json numbers, one change:
   notes/MYE-pharm-ch1-v3.pdf (1,936,590 B, 101 pages, sha256 77d04010...)
   notes/MYE-pharm-ch2-v2.pdf (2,224,011 B, 111 pages, sha256 38c29349...)
   notes/books.json: ch1 p=101 f=notes/MYE-pharm-ch1-v3.pdf s=1.9 MB;
                     ch2 p=111 f=notes/MYE-pharm-ch2-v2.pdf s=2.2 MB
   The old files stay in the tree. Nothing is deleted.
2. The Sakina batch: ten assets already in release tag sakina-v1, five entries already in
   data/sakina-videos.json (117 videos).
3. The /pf/* stopgap line removed from _redirects. The paid block lines stay.
4. The download counter on D1: functions/dlc.js (commit 542d274) plus a new D1 binding.

The counter is its own commit and its own concern. Reverting it does not touch the pharm
files, and reverting pharm does not touch the counter.

## Counter: exact steps

a. Create the database:
   POST /accounts/<acct>/d1/database  {"name":"mye-downloads"}
   Record the uuid.
b. Create the table (wrangler d1 execute, or the HTTP query endpoint):
   CREATE TABLE IF NOT EXISTS dl_count (
     k TEXT PRIMARY KEY,
     n INTEGER NOT NULL DEFAULT 0,
     updated_at TEXT
   );
c. Add the binding WITHOUT touching anything else. GET the project, copy
   deployment_configs.production exactly, add one key, PATCH that one object back:
   d1_databases: {"DL_D1": {"id": "<uuid>"}}
   Then GET again and diff against the saved copy: the only difference must be
   d1_databases. If any other field moved, undo the PATCH before deploying.
d. Deploy. Then prove:
   - one download from the app increments dl:tot:pack by exactly 1 (read the row before
     and after; the reply must say store:"d1");
   - remove the binding (or simulate failure) and confirm the same request answers
     store:"kv" and KV's dl:tot:pack increments. Restore the binding afterwards.

## Reverting the counter in one step

Remove the DL_D1 binding from the project's production config. The code falls back to KV
on its own - no redeploy, no data loss, and counting continues in KV exactly as before.
Do not remove the KV keys or the AUDIT_KV binding until D1 has counted real downloads on
the live site for a full day.
