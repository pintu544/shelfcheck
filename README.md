# ShelfCheck

A warehouse shelf-audit cell for the **Cyberwave Builders Program, Cohort 3
(Simulation Track)**.

An SO-101 arm scans a simulated warehouse shelf, counts the cartons it
sees, compares the count against the expected stock list, and flags
mismatches on a live dashboard — with a human approve/reject step before
any stock record is corrected. Everything runs in simulation; no physical
robot is involved.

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
  compare engine, local FastAPI on `127.0.0.1:8000`).
- `dashboard/` — Next.js + TypeScript warehouse-ops dashboard (port 3000,
  deployed on Vercel).
- `fixtures/layouts/` — seeded shelf layouts with known ground truth.
- `docs/` — build notes and run records.

## Slice plan

| Slice | When | Scope |
|---|---|---|
| 1 | 1–3 Dec 2026 | Account + first arm moving (deliberately light) |
| 2 | 4–8 Dec 2026 | Shelf scene + YOLO count loop; 5 seeded layouts, accuracy harness |
| — | 9–14 Dec 2026 | **Pause** — AI BuildFest + BUILD 2036 finale in Indore |
| 3 | 15–22 Dec 2026 | Dashboard + approval flow + demo video |
| 4 | 23–31 Dec 2026 | Buffer + submit (filing target 30 Dec) |

**Submission deadline: 31 December 2026.**

## Submission

Demo video (≤2 min, real sim + real dashboard) + this public repo +
Discord `#show-your-build` post link. Top 10 projects win $250; the
program bar is shipping a working automation.

## Status

Slice 1 done (first arm moving in Playground, 1 Dec 2026). Slice 2 in
progress: scene decision recorded — code-defined scene, not the Studio
environment assistant (see `docs/slice2-scene-decision.md`).

Slice 2 status (1 Dec 2026): 5 seeded layouts + scene builds done;
YOLO count loop exact on the sparse layout (aisle-3-shelf-a, 12/12)
but **accuracy 1/5 = 20% across the harness — BELOW the 90% target**
(see `docs/slice2-accuracy.md`). The lower (shadowed) row of dense
shelves is what YOLO misses; fixes attempted are in
`docs/slice2-yolo-detection.md`. The claim is not adjusted — 20% is
what the harness measured.
