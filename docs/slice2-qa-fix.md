# Slice 2 — QA re-verification of the T-2.7 fix pass (wider 4-bay shelf)

Reviewer: fresh subagent (did not build Slice 2 or the fix pass). Date: **1 Dec 2026**.
HEAD under review: `60b5bd3` (all four fix-pass commits verified on `origin/main`,
tree clean at review start).

## Verdict: PASS — Slice 2 closes. 0 Critical, 0 High, 2 Lows

The T-2.6 blocker (H-1: accuracy 20% vs the 90% target) is closed by the
fix the maintainer chose — option (c), the wider-shelf redesign — as measured, not
as asserted: my independent harness re-run reproduces **5/5 exact = 100%**,
75/75 cartons, zero misses. The trade-off is recorded honestly everywhere
it matters (see below): the layouts got easier, the detector did not get
better, and the 20% before-number stands next to the 100% after-number.
The two Lows are evidence hygiene and a missing guardrail; neither changes
the measured number, and both carry to Slice 3.

## Is the 100% accuracy number verified? Yes — independently reproduced

My harness re-run (`robot/.venv/bin/python robot/accuracy.py`,
started 20261201T054810Z, finished 055716Z, evidence
`docs/slice2-accuracy-20261201T054810Z.json` + `.md`) reproduces the
builder's run 20261201T053622Z **layout for layout**:

| Layout | Expected | Builder run | QA re-run | Missed |
|--------|---------:|------------:|----------:|-------:|
| aisle-3-shelf-a | 12 | 12 exact | 12 exact | — |
| aisle-3-shelf-b | 18 | 18 exact | 18 exact | — |
| aisle-3-shelf-c | 15 | 15 exact | 15 exact | — |
| aisle-4-shelf-a | 16 | 16 exact | 16 exact | — |
| aisle-5-shelf-a | 14 | 14 exact | 14 exact | — |
| **Total** | **75** | **75** | **75** | **0** |

**5/5 = 100%, `target_met: true`.** Zero pose errors and zero sim deaths
in my run (10 pose-runs). Per-layout count/compare evidence is in
`docs/slice2-count-*-20261201T0548*.json` / `055*.json`,
`docs/slice2-compare-*-20261201T055*.json`, frames in
`docs/slice2-frames-*-20261201T0548*/055*/`.

## Findings (each reproduced, none taken on trust)

### L-1 (Low): the 053219Z verification run's "exact" rests partly on a duplicated frame

The redesign doc discloses that the pose-1 sim died mid-sweep in the
first shelf-a verification run (`SimulationNotRunningError` at
pan-centre) and says the run "still came out exact from the captured
frames". What it does not say: one of those captured frames is not a
genuine observation. Reproduced by md5:

- `docs/slice2-frames-aisle-3-shelf-a-20261201T053219Z/frame-p1-0-pan-left.jpg`
  is **byte-identical** (md5 `8289ee56…`) to
  `frame-p0-2-pan-right.jpg` in the same directory. In the clean runs
  (053413Z, 053655Z) the same two filenames differ.
- The pose-1 frame is therefore a stale frame served by the cloud
  camera feed after the pose-1 sim died — the last good frame, from
  pose 0. Its detections are identical to the pose-0 pan-right frame's
  (same bboxes, same confidences), re-interpreted under the pose-1
  pixel map. The inter-pose shift (≈ +2.02 m) lands the left-half
  intervals on the right-half cartons, so the run still counted 12/12
  with the right per-SKU totals — numerically correct, evidentially
  unsound for the right half.

This does **not** touch the 100% claim: the claim rests on the clean
run 2 (053413Z, 6/6 frames, `pose_errors: []`, verified) and the
clean harness run, both now confirmed by my clean re-run. It is a
record-hygiene issue in one committed evidence file: the doc should
have flagged the duplicate, not just the sim death. No action needed
on the evidence itself (the file is a faithful record of what the
loop captured, stale frame included) — but Slice 3's dashboard/video
must not cite run 053219Z as a clean verification.

### L-2 (Low): the count loop has no frame-freshness guard — stale frames recur

`robot/count_loop.py` takes whatever `cam.get_frame(source="cloud")`
returns and never checks whether it is a repeat. Reproduced across
both the builder's and my runs — within-pose duplicates, all
byte-identical:

- Builder harness run: shelf-b pose-0 pan-left == pan-centre;
  shelf-c all three pose-0 frames identical, pose-1 pan-left ==
  pan-centre; shelf-4a and shelf-5a pose-0 pan-left == pan-centre.
- My re-run: shelf-b, shelf-c and shelf-4a pose-0 all three waypoint
  frames identical. (Shelf-a and shelf-5a had no duplicates.)

Within-pose duplicates are harmless for counting — same pose, same
pixel map, same coverage; they only make the 3-waypoint sweep
redundant (the camera is fixed and the scene is static; only the arm
moves, barely in frame, so distinct waypoint images add almost
nothing). The risk is the cross-pose case (L-1): a stale frame from
the other pose is silently re-interpreted under the wrong map. A
false exact from that needs a coincidence of layout symmetry, and a
pose failure is recorded in `pose_errors`, so the practical risk is
low — but the loop cannot currently tell a genuine observation from a
cached one. Carried to Slice 3: hash frames per run, warn on
duplicates, and consider flagging a pose whose frames are all
identical to another pose's.

## What verified clean (reproduced, not taken on trust)

- **Commits on origin.** `ba2a02e` (fixtures), `832947c` (scenes +
  L-2), `7f67ec1` (two-pose loop), `60b5bd3` (harness + docs) all
  exist on local main and `origin/main` at `60b5bd3`; tree was clean
  at review start. Each commit's file list matches its claimed scope.
- **Counts/SKUs unchanged.** Diffed all 5 fixtures against
  `9d74558` (pre-redesign): carton counts 12/18/15/16/14, SKU sets
  3/3/4/5/6, per-SKU quantities, carton ids, left-to-right order and
  the `skus` block (asset + scale) are all identical. Only shelf
  width, zones and x positions changed.
- **Shelf geometry is really 4.04 m / 4 bays.** Fixture `shelf`
  blocks: `width_m` 3.04 → 4.04, `zonesPerLevel` 3 → 4
  (`left | centre-left | centre-right | right`), depth 0.5, height
  1.3, `level_z` 0.42/1.02 unchanged. `robot/build_scene.py` is
  fixture-driven (`bays = len(zonesPerLevel)`, bay_width 1.0 m). All
  5 rebuilt scene-build evidence files (052451Z–052758Z) read
  `shelf_width_m: 4.04`, `shelf_bays: 4`, `environment_created:
  true`, and the compiled `shelf_array` bbox is
  (−2.02, −0.9, 0.1)..(2.02, −0.4, 1.3) on every layout — exactly
  the doc claim.
- **Gaps and margins as claimed.** Wall-to-wall gaps recomputed from
  fixture x positions with the asset dims × scale
  (`robot/layouts.py` `carton_dims_m`): shelf-a 0.433/0.433 m,
  shelf-b 0.241/**0.102** m, shelf-c 0.234/0.329 m, shelf-4a
  0.250/0.237 m, shelf-5a 0.332/0.334 m — the doc's table matches
  (0.433 vs 0.434 is rounding). The old densest gap recomputes to
  **0.015 m** on both shelf-b levels, confirming the "was ~0.015 m"
  claim. Edge margins are exactly **0.120 m** on both sides of all
  5 layouts. All 5 fixtures validate PASS, exit 0.
- **Two-pose loop + calibration.** `robot/count_loop.py`:
  `COUNT_POSES = [(−1.01, −2.2, 1.15), (1.01, −2.2, 1.15)]`,
  yaw 90, 3 waypoints per pose; `X_MAP_A = 209.4`,
  `X_MAP_B_BY_POSE = {−1.01: 529.4, 1.01: 111.3}`,
  `Y_BAND_SPLIT = 256` — exactly as documented, and the harness
  count evidence carries the same `x_map`. Shelf-a stayed exact
  12/12 in both post-redesign verification runs (053219Z, 053413Z).
- **L-1 (QA T-2.6) actually fixed.** `robot/accuracy.py` writes the
  summary to timestamped `docs/slice2-accuracy-<ts>.md` only; no
  write to the plain `docs/slice2-accuracy.md` remains. Behaviour
  confirmed: the 20% record's md5 is unchanged through my run
  (`8a9bd4a0…`, last touched by `9d74558`), and my run wrote its
  own `docs/slice2-accuracy-20261201T054810Z.md`. The 20% record
  still reads 1/5 = 20% — BELOW TARGET — as the committed record of
  the pre-redesign runs.
- **L-2 (QA T-2.6) actually fixed.** `robot/build_scene.py` only
  writes a scene-build evidence file when something was created
  (`env_created or prims_created or new_twins`); reuse-only runs
  print a note and write nothing. Behaviour confirmed twice: the
  builder's harness run wrote no new scene-build file (latest is
  052758Z, before the 053622Z run), and neither did mine (still 31
  files total). Code and behaviour agree.
- **Trade-off recorded honestly, in all three places.** README
  ("accuracy 5/5 = 100% … after the T-2.7 wider 4-bay shelf
  redesign … Before the redesign the same harness measured 1/5 =
  20% … the redesign makes layouts easier to count (real gaps) —
  it is not a detector fix, and YOLO's lower-row weakness is
  unchanged"), `spec/DESIGN.md` T-2.7 section ("Honest trade-off
  (recorded, not hidden)" with the before/after numbers side by
  side), and `docs/slice2-4bay-redesign.md` (same, plus "the next
  fix is (a) fine-tune YOLO or (b) a classical-CV detector — not
  another shelf change"). No inflated claim found anywhere in
  tracked files; `TARGET_ACCURACY = 0.90` in `robot/accuracy.py`.
- **SimulationNotRunningError: one-off, not reproduced.** My run had
  zero pose errors across 10 pose-runs, and the builder's run 2 and
  harness run were clean. The single occurrence (053219Z) is a
  transient platform failure, handled gracefully by design (pose
  recorded, other pose runs, no crash). The recurring part is the
  stale-frame behaviour behind it — see L-2.
- **Secrets, weights, pins.** No API key or token in any tracked
  file (`git grep` clean — the one hit is the `<redacted>`
  placeholder in `robot/README.md`); `robot/.env` never committed
  (`git log --all -- robot/.env` empty) and gitignored. YOLO
  weights (~704 MB) gitignored, 0 tracked. `robot/requirements.txt`
  pins `cyberwave==0.7.6` and `paho-mqtt==2.2.0`.

## Environment note

All re-runs executed against the live Cyberwave sim (MuJoCo) from
this VM with the existing account/credits — no environment failure
occurred during QA. My re-run took ~9 minutes of sim time across
5 layouts (054810Z–055716Z).

## Slice 3 carry-overs

1. L-2 above: add a frame-freshness check to the count loop (hash
   frames, warn on duplicates; flag a pose whose frames all match
   another pose's).
2. The dashboard must show the 100% number **as measured on the
   redesigned layouts, alongside the 20% before-number** — never as
   proof the detector improved. YOLO's lower-row weakness is
   unchanged; any claim about denser shelves needs a new
   measurement, not this one.
3. The 3-waypoint sweep yields effectively one distinct image per
   pose on several layouts (static scene, fixed camera) — the sweep
   is mostly redundant evidence, not extra coverage. Keep it (it
   exercises the arm), but do not cite frame count as coverage
   depth.
