# Slice 2 — QA pass (T-2.6)

Reviewer: fresh subagent (did not build this slice). Date: **1 Dec 2026**.
HEAD under review: `9d74558` (all commits verified on `origin/main`, tree
clean at review start).

## Verdict: FAIL (conditional) — 1 High, 0 Critical, 2 Lows

The slice's engineering is complete and honestly reported — every
builder claim I tested reproduced. But the slice does not meet its
headline target: **measured accuracy is 20% (1/5 layouts exact)
against a 90% target**, reproduced exactly by my independent harness
re-run. That is the single blocking finding (H-1). It is a capability
gap, not a reporting failure: the builder documented the miss and did
not adjust the claim. Closing Slice 2 needs the maintainer's decision on the
follow-up, not a code fix from the builder.

## H-1 (High): accuracy 20% vs the 90% target — reproduced exactly

Spec: T-2.5 / GRILL Q1 require ≥90% of layouts counted exactly.
Measured: **1/5 = 20%**, `target_met: false`, in both of the builder's
harness runs and in mine.

My independent re-run (`robot/.venv/bin/python robot/accuracy.py`,
started 20261201T044246Z, evidence
`docs/slice2-accuracy-20261201T044246Z.json`) reproduced the builder's
run 2 **carton for carton**:

| Layout | Expected | Builder run 2 | QA re-run | Missed (identical) |
|--------|---------:|--------------:|----------:|--------------------|
| aisle-3-shelf-a | 12 | 12 exact | 12 exact | — |
| aisle-3-shelf-b | 18 | 6 | 6 | C-001–C-008, C-010, C-011, C-014, C-015 (12) |
| aisle-3-shelf-c | 15 | 11 | 11 | C-003, C-005, C-006, C-007 (4) |
| aisle-4-shelf-a | 16 | 15 | 15 | C-012 (1) |
| aisle-5-shelf-a | 14 | 12 | 12 | C-004, C-006 (2) |

Total counted **56/75** in both runs. Misses: 19, of which **14 are
level 1 (lower, shadowed row) and 5 are level 2** — counted from the
run-2 exceptions, matching the builder's statement. The root cause as
documented is YOLO's domain gap on the lower row of dense shelves
(confidences ~0.04–0.06, at/below the 0.05 threshold); the fixes
attempted (threshold, prompts, shelf colour, camera poses, bigger
models, asset swap, coverage matcher) are fairly reported in
`docs/slice2-yolo-detection.md` — see the review note below.

Close-out for H-1 is the maintainer's decision, one of: (a) fine-tune YOLO on
sim renders with auto-labels from the fixture (the doc's recommended
honest fix); (b) a classical-CV detector for the lower row; (c) a
wider-shelf fixture/scene redesign; (d) a spec amendment accepting a
lower accuracy target. Until one is chosen, Slice 2 is not done
against its target, and Slice 3's dashboard must show the real 20%,
not the 90% target.

Note on stability: the builder's doc says detection varies run to run
(shelf-b 8/18 in run 1 vs 6/18 in run 2). My run reproduced run 2
exactly on all 5 layouts, so 20% is stable across the two latest runs
— but run 1 vs run 2 did differ, so treat 20% as a point measurement
with run-to-run variance, not a stable constant.

## L-1 (Low): `slice2-accuracy.md` is still overwritten on every harness run

Slice 1 QA's L-1 (timestamped evidence paths) was only partly carried:
the harness JSONs are timestamped, but `robot/accuracy.py` still
regenerates the single `docs/slice2-accuracy.md` on every run.
Reproduced: my re-run overwrote the committed run-2 summary (git diff
showed 2 lines changed); I restored it with `git checkout`. No
committed evidence was lost this time because I backed it up first —
the next re-run without a backup would silently replace the record.
Carried to Slice 3: write the summary to a timestamped filename (or
skip regenerating the `.md`).

## L-2 (Low): `build_scene.py` writes a redundant evidence file on reuse-only runs

Confirmed three ways: (1) the code writes the evidence JSON
unconditionally at the end of `build()` (`robot/build_scene.py`,
evidence dict + `json.dump`, no reuse early-return); (2) the
shelf-a scene-build files from run 1 (041927Z) and run 2 (043248Z)
are identical except `started_at_utc`; (3) my own re-run logged
`[build] reusing environment: e750ffbf-…` and then `[build] evidence
written to …044246Z.json`. Each harness run adds 5 near-duplicate
files. Harmless clutter, not a correctness issue. Carried to Slice 3:
skip writing evidence when nothing was placed (or write a one-line
"reused" note).

## L-3 (Low): TASKS.md T-2.3/T-2.4/T-2.5 were unticked — FIXED in this pass

The builder claimed T-2.3/T-2.4/T-2.5 done but left the spec
checklist unchecked. I ticked all three with DONE notes plus T-2.6
in this QA pass (spec file is local, not in the repo — same as
Slice 1). No code impact.

## What verified clean (reproduced, not taken on trust)

- **Commits on origin.** `0895096` (T-2.1), `eb1987e` + `5644b0e`
  (T-2.2), `6e15e7d` (T-2.3), `94ce914` (T-2.4), `9d74558` (T-2.5)
  all exist on local main and `origin/main` at `9d74558`; tree was
  clean at review start. The unclaimed `d65caf4` (generic-box →
  open-carton-box) is a legitimate documented fix: the asset lists
  only `['playground']` in `supported_simulation_backends`, so
  MuJoCo refused to start 3 layouts in run 1.
- **T-2.1 scene decision.** The assistant was genuinely tried twice
  (`docs/slice2-scene-decision.md` + two timestamped try JSONs):
  attempt 1 default model out of quota (backend 400), retry built a
  shelf with 0 cartons and no camera; attempt 2 placed 17/18 with 2
  exact position duplicates and no SKU distinction. Code-defined
  scene is the right call against the T-2.1 criterion.
- **T-2.2 fixtures.** All 5 validate PASS, exit 0
  (`robot/layouts.py validate fixtures/layouts/*.json`): 12/18/15/16/
  14 cartons, 3/3/4/5/6 SKUs. The validator is not a rubber stamp —
  the doc records a corrupted-copy negative check (zone + spacing
  violations reported, exit 1).
- **T-2.3 count loop.** Re-verified from the builder's evidence file
  (`docs/slice2-count-aisle-3-shelf-a-20261201T041246Z.json`):
  `exact: true`, counted 12/12, `cartons_seen` 12, missed [];
  per-frame coverage 12/12 in all 3 frames (16/15/15 detections).
  YOLOE-11s-seg, 5 prompts, conf 0.05 — matches the doc. My own
  harness re-run independently counted shelf-a 12/12 (PASS).
- **T-2.4 compare engine.** Re-ran both directions myself:
  shelf-a → PASS, 12/12, 0 exceptions, exit 0; shelf-b →
  FAIL, 6/18, 12 exceptions, exit 1. Exceptions carry evidence
  frames + frames dir. The PASS/FAIL validation is real.
- **Calibration constants.** `pixel_x = 216.2 * world_X + 317.8`,
  band split 256 — present in `robot/count_loop.py` (X_MAP_A/B,
  Y_BAND_SPLIT) exactly as documented.
- **Claim NOT adjusted.** The 20% / below-target number is stated
  as-is in `docs/slice2-accuracy.md`, `docs/slice2-yolo-detection.md`
  and the repo README ("accuracy 1/5 = 20% … BELOW the 90%
  target"). No inflated claim found anywhere in tracked files.
  `TARGET_ACCURACY = 0.90` in `robot/accuracy.py`.
- **Secrets.** No API key or token in any tracked file (`git grep`
  clean); `robot/.env` exists locally, is gitignored, and has never
  been committed (`git log --all -- robot/.env` empty). No `.env` in
  any commit.
- **YOLO weights.** `robot/weights/` holds 5 files (~720 MB:
  yoloe-11s/11m-seg, yolo26n/m, mobileclip_blt.ts) — all gitignored
  (`*.pt`, `mobileclip_blt.ts`); none tracked.
- **L-2 carry (pins).** `robot/requirements.txt` pins
  `cyberwave==0.7.6` and `paho-mqtt==2.2.0`.
- **Detection findings doc.** `docs/slice2-yolo-detection.md` is a
  fair report: 12 experiments tabulated with results including the
  failures (0/12 raw, bigger models worse, cloud model 0), the
  brown-shelf contrast explanation, the camera-pose findings
  (yaw=90 faces the shelf; `edit_rotation` mid-sim does nothing;
  BGR frame order), and the coverage-matcher rationale. The residual
  gap (lower row) is stated as the blocker with three candidate
  follow-ups explicitly NOT attempted. No overclaim found in it.

## Environment note

All re-runs executed against the live Cyberwave sim (MuJoCo) from
this VM with the existing account/credits — no environment failure
occurred during QA. Sim time is billable (~0.60 credits/hour); the
QA re-run consumed roughly 25 minutes of sim time across 5 layouts.

## Slice 3 carry-overs

1. H-1 decision (the maintainer): fine-tune vs classical-CV vs wider shelf
   vs amended target. The dashboard must show the measured 20%.
2. L-1: timestamp the accuracy summary (or stop regenerating it).
3. L-2: skip evidence writes on reuse-only scene builds.
4. The count pose / pixel map is calibrated for (0,-2.2,1.15)
   yaw=90 at 640 px only — a different pose or frame size needs
   recalibration (noted in the detection doc).
