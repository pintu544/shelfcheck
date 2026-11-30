# dashboard/ — warehouse-ops dashboard (Next.js + TypeScript)

The operator-facing half of ShelfCheck: pick a layout, run an audit, and
review the results.

## What it will do (Slice 3)

- Live run view: sim status, sweep progress, latest camera frame.
- Compare table per SKU: expected / counted / variance / status pills
  (Match / Shortage / Overage / Unknown), mismatches highlighted.
- Exception list with evidence frames; Approve / Reject on each exception,
  appended to a decision log with timestamps — no correction without a
  human click.
- Shift audit report: layouts audited, count accuracy, exceptions
  raised/resolved, decisions. Printable.

## Setup

```bash
npm install
npm run dev   # http://localhost:3000 (check the port is free first)
```

The dashboard talks to the robot loop over local HTTP
(`http://127.0.0.1:8000`) only. It never touches Cyberwave directly.

## Status

Scaffold only — package.json + placeholder page. The real dashboard
lands in Slice 3.
