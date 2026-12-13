#!/usr/bin/env node
// panel project: tools/assert-headers.mjs
// Build-time gate. Run it in the build after the source is assembled and before deploy.
// It fails the build if the middleware that carries the panel's headers and CSRF gate is missing
// or has lost any of its required parts. A build that cannot prove this must not ship.

import { readFileSync, existsSync } from 'node:fs';

const FILE = process.argv[2] || 'functions/_middleware.js';
const REQUIRED = [
  "frame-ancestors 'none'",
  "X-Frame-Options', 'DENY",
  'Strict-Transport-Security',
  "delete('Access-Control-Allow-Origin')",
  "error: 'origin'",
  "error: 'csrf'",
  'mye_csrf',
  'x-mye-csrf'
];

if (!existsSync(FILE)) {
  console.error(`\n[panel-gate] FAIL: ${FILE} is missing from the build source.`);
  console.error('[panel-gate] Without it the panel ships with no CSP, no frame protection, no HSTS and no CSRF gate.\n');
  process.exit(1);
}

const src = readFileSync(FILE, 'utf8');
const missing = REQUIRED.filter((needle) => !src.includes(needle));

if (missing.length) {
  console.error('\n[panel-gate] FAIL: the middleware no longer contains:');
  for (const m of missing) console.error('  - ' + m);
  console.error('\n[panel-gate] A panel build must not ship without these.\n');
  process.exit(1);
}

console.log(`[panel-gate] OK: ${FILE} carries all ${REQUIRED.length} required protections.`);
