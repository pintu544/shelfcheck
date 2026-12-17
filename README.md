# ShelfCheck

A warehouse shelf-audit cell for the **Cyberwave Builders Program, Cohort 3
(Simulation Track)**.

An SO-101 arm scans a simulated warehouse shelf, counts the cartons it
sees, compares the count against the expected stock list, and flags
mismatches on a live dashboard — with a human approve/reject step before
any stock record is corrected. Everything runs in simulation; no physical
robot is involved. The hosted dashboard at https://shelfcheck.tech shows
the measured 1 Dec 2026 run — **Run audit** needs a reachable robot loop
(`ROBOT_SCAN_URL`); without one it returns an honest offline 503 instead
of fake results.

## How it works

1. The operator picks a seeded shelf layout and clicks **Run audit**.
2. The Python robot loop (`robot/`) sweeps the SO-101 arm through fixed
   waypoints in the MuJoCo sim, captures a camera frame per waypoint, and
   counts cartons per SKU with YOLO — deduped by shelf zone, so a carton
   seen from two waypoints counts once.
3. The dashboard (`dashboard/`) shows expected vs counted per SKU, an
   exception list with frame evidence for every mismatch, and a shift audit
   report with the measured count accuracy.
4. The operator approves or rejects each exception. Nothing is marked
   corrected without a human click.

## Layout

- `robot/` — Python 3.10+ robot loop (Cyberwave SDK, YOLO counting,
  compare engine, local FastAPI). The hosted dashboard calls it only via
  the `ROBOT_SCAN_URL` env var (unset = honest offline; never 127.0.0.1
  from the hosted site).
- `dashboard/` — Next.js + TypeScript warehouse-ops dashboard (port 3000,
  deployed on Vercel).
- `fixtures/layouts/` — seeded shelf layouts (shelf-building fixtures).
- `fixtures/stock/` — separate stock list (system qty). For measured
  layouts it currently mirrors layout counts; missing/extra/swapped
  mismatches are exercised via `fixtures/scenarios/` + `--stock`, and
  mixed (unbalanced) via an inline case — all tested in
  `robot/test_compare.py`. A live sim-robot mismatch run on
  17 Dec 2026 (below) seeded one SKU-A carton missing from Shelf B.
- `docs/` — build notes and run records.

## Run locally

Dashboard (shows the measured 1 Dec 2026 run; live audit needs a reachable
robot loop via `ROBOT_SCAN_URL`, otherwise it honestly reports offline):

```bash
cd dashboard
npm install
npx tsc --noEmit
npm run dev   # http://localhost:3000 — check the port is free first
```

Compare-engine tests (separate stock list, missing/extra/swapped/mixed,
plus full-path regression: discrepant stock list through `compare_layout`
printing stock-variance exceptions without crashing):

```bash
python3 -m unittest robot.test_compare -v   # from the repo root, 10 tests
```

Robot loop: see [`robot/README.md`](robot/README.md) (Python 3.10+ venv,
`pip install -r requirements.txt`, Cyberwave API key in `robot/.env` —
never committed).

## Slice plan

| Slice | When | Scope |
|---|---|---|
| 1 | 1–3 Dec 2026 | Account + first arm moving (deliberately light) |
| 2 | 4–8 Dec 2026 | Shelf scene + YOLO count loop; 5 seeded layouts, accuracy harness |
| — | 9–14 Dec 2026 | **Pause** — AI BuildFest + BUILD 2036 finale in Indore |
| 3 | 15–22 Dec 2026 | Dashboard + approval flow + demo video |
| 4 | 23–31 Dec 2026 | Buffer + submit (filing target 29 Dec) |

**Submission deadline: 31 December 2026.**

## Submission

Demo videos + this public repo + Discord `#show-your-build` post link.
Top 10 Simulation Track projects win $250. Note honestly: the voiced
demo is a narrated walkthrough of the measured run, and the mismatch
demo is a real dashboard recording of synthetic scripted cases. The
live sim-robot mismatch run itself happened 17 Dec 2026: one SKU-A
carton seeded missing from Shelf B (layout `aisle-3-shelf-b-missing`,
17 cartons placed); the SO-101 sweep counted SKU-A 7 / SKU-B 6 /
SKU-C 4 against a stock list of 8/6/4 and raised exactly one
missing-carton (stock-variance −1) exception for human approval.
Evidence: `docs/slice2-count-aisle-3-shelf-b-missing-20261217T073100Z.json`,
`docs/slice2-compare-aisle-3-shelf-b-missing-20261217T073243Z.json`,
frames in `docs/slice2-frames-aisle-3-shelf-b-missing-20261217T073100Z/`.

- **Live dashboard:** https://shelfcheck.tech
- **Mismatch demo (real dashboard recording):** [`docs/shelfcheck-mismatch-demo.mp4`](docs/shelfcheck-mismatch-demo.mp4) — synthetic missing case approved, swapped case rejected (demo decisions, nothing written).
- **Voiced demo (narrated walkthrough of the measured 1 Dec run, not a
  live mismatch run):** [`docs/shelfcheck-demo-voiced.mp4`](docs/shelfcheck-demo-voiced.mp4)
  (60.9 s, script in `docs/shelfcheck-demo-voiced-script.md`)
- **Discord post:** https://discord.com/channels/1442924068218081466/1565824190039326922/threads/1581336579408928930
  (`#show-your-build`, 12 Dec 2026)

Filing target: **29 December 2026** (hard deadline 31 December 2026).

## Status

All slices built. Slice 1 done (first arm moving in Playground, 1 Dec
2026). Slice 2 done: code-defined scene, not the Studio environment
assistant (see `docs/slice2-scene-decision.md`), accuracy harness
passing (below). Slice 3 done: dashboard with compare table, approval
flow and honest accuracy panel, live at https://shelfcheck.tech, plus
the voiced demo video above. Discord `#show-your-build` post live
since 12 Dec 2026. Remaining: file the submission by 29 Dec 2026.

Slice 2 status (1 Dec 2026): **accuracy 5/5 = 100% across the harness
— TARGET MET (≥90%)**, after the T-2.7 wider 4-bay shelf redesign
(see `docs/slice2-accuracy-20261201T053622Z.md` and
`docs/slice2-4bay-redesign.md`). Before the redesign the same harness
measured 1/5 layouts = 20% (56/75 cartons counted; 19 missed, mostly
lower row) on the 3.04 m shelf (see `docs/slice2-accuracy.md`);
the redesign makes layouts easier to count (real gaps) — it is not a
detector fix, and YOLO's lower-row weakness is unchanged. All 75
cartons counted exactly (12/18/15/16/14 per layout, 0 misses),
reproduced in a second run (`docs/slice2-accuracy-20261201T054810Z.md`).

Verified 17 Dec 2026: shelfcheck.tech 200, `/api/audit` honest 503
offline, `python3 -m unittest robot.test_compare` 10/10, dashboard
`npx tsc --noEmit` passes.
