# Slice 2 — T-2.7 fix pass: wider 4-bay shelf (the maintainer's pick)

Date: **1 Dec 2026**. QA (T-2.6) measured accuracy **20% (1/5 layouts
exact)** against the 90% target, reproduced carton for carton. the maintainer
chose option (c), the wider-shelf redesign, over (a) fine-tuning YOLO
and (b) a classical-CV lower-row detector.

## What changed

**Shelf — 3.04 m / 3 bays → 4.04 m / 4 bays.** `shelf_array` with
bays 4 × bay_width 1.0 m (was 3), 2 levels, depth 0.5 m, height 1.3 m,
level_z L1 0.42 / L2 1.02 unchanged. Compiled bbox read-back
confirms (−2.02, −0.9, 0.1) .. (2.02, −0.4, 1.3). Zones are now 4
per level (`left | centre-left | centre-right | right` = quarters).

**Placement — equal gaps.** Cartons spread across the usable width
(0.12 m edge margins) with equal wall-to-wall gaps per level. Counts
and SKUs UNCHANGED: 12/18/15/16/14 cartons, 3/3/4/5/6 SKUs, same
per-SKU quantities, scales and left-to-right order.

| Layout | Gap L1 | Gap L2 |
|--------|-------:|-------:|
| aisle-3-shelf-a | 0.434 m | 0.434 m |
| aisle-3-shelf-b | 0.241 m | **0.102 m** (was ~0.015 m) |
| aisle-3-shelf-c | 0.234 m | 0.329 m |
| aisle-4-shelf-a | 0.250 m | 0.237 m |
| aisle-5-shelf-a | 0.332 m | 0.335 m |

**Camera — one pose → two poses.** A 4.04 m shelf does not fit the
single count pose's frame (640 px ≈ 2.96 m of shelf at ~209 px/m).
The count loop now runs two sim sessions per layout, camera x
**−1.01 m and +1.01 m** (centres of the two shelf halves), same y
−2.2, z 1.15, yaw 90, three sweep waypoints each. A pose that fails
is recorded (`pose_errors`) and the other pose still runs; only a
total failure (no frames) aborts the count.

**Pixel map — recalibrated per pose.** Probe (`/tmp/calibrate_pose.py`,
rebuilt shelf-a scene, 14 matched YOLOE boxes): joint least-squares
fit, shared slope, per-pose intercept — `pixel_x = 209.4 * world_X +
B`, B = 529.4 (cam x −1.01) / 111.3 (cam x +1.01), max residual
7.5 px (per-pose fits: left a=213.5/b=534.0 resid 3.8; right
a=207.9/b=112.2 resid 8.0). The Y band split (256) is unchanged —
probe level-1 box centres 325–328, level-2 198–202.

**QA findings fixed in this pass:**
- **L-1:** `robot/accuracy.py` now writes the summary to a
  timestamped `docs/slice2-accuracy-<ts>.md` instead of overwriting
  the single `docs/slice2-accuracy.md` on every run. The pre-redesign
  summary stays as the committed record of the 20% runs.
- **L-2:** `robot/build_scene.py` only writes a scene-build evidence
  file when something was actually created (new env, new primitive,
  new twin); reuse-only runs print a note and write nothing. The
  shelf primitive is now fixture-driven (bays = len(zonesPerLevel)).

## Trade-off (honest, not hidden)

This redesign makes the layouts **easier to count** — real gaps
between cartons, so adjacent boxes stop merging into one visual mass.
It does **NOT** fix YOLO's lower-row weakness: a photo-trained
detector at conf ~0.05 still has the same domain gap on the shadowed
row. The accuracy number below is measured on easier layouts and
must be reported alongside the before number (20% on the 3.04 m
shelf), not as proof the detector improved. If accuracy is still
below 90% after this one redesign pass, the next fix is (a)
fine-tune YOLO or (b) a classical-CV detector — not another shelf
change.

## Verification — shelf-a stays exact

`robot/count_loop.py --layout aisle-3-shelf-a`, two runs after the
redesign: **EXACT 12/12 both times** (SKU-A 6 / SKU-B 4 / SKU-C 2).
Run 1 (evidence
`docs/slice2-count-aisle-3-shelf-a-20261201T053219Z.json`) had a
transient platform failure — the pose-1 sim died mid-sweep
(`SimulationNotRunningError` at pan-centre) — and still came out
exact from the captured frames; run 2
(`docs/slice2-count-aisle-3-shelf-a-20261201T053413Z.json`) was clean
6/6 frames. The sim death was not reproduced on re-run.

## Accuracy harness — post-redesign

Harness run `20261201T053622Z`, ~9 min, all 5 layouts clean (6/6
frames each, zero pose errors, zero sim deaths):

| Layout | Expected | Counted | Missed | Verdict |
|--------|---------:|--------:|-------:|---------|
| aisle-3-shelf-a | 12 | 12 | — | EXACT |
| aisle-3-shelf-b | 18 | 18 | — | EXACT |
| aisle-3-shelf-c | 15 | 15 | — | EXACT |
| aisle-4-shelf-a | 16 | 16 | — | EXACT |
| aisle-5-shelf-a | 14 | 14 | — | EXACT |
| **Total** | **75** | **75** | **0** | **5/5 = 100%** |

**Accuracy: 5/5 exact = 100% — TARGET MET (≥90%).** Evidence:
`docs/slice2-accuracy-20261201T053622Z.json` + `.md`; per-layout
count/compare evidence in `docs/slice2-count-*-20261201T053*.json`
and `docs/slice2-compare-*-20261201T054*.json`.

Before / after, same harness, same counts:
- **Before (3.04 m shelf): 1/5 = 20%** (56/75 cartons; 19 misses,
  14 on the lower row).
- **After (4.04 m shelf): 5/5 = 100%** (75/75 cartons, 0 misses).

L-2 verified in this run: all 5 scene builds were reuse-only and
wrote no evidence file (no new `slice2-scene-build-*` files in the
harness window).

## Closing note

The target is met on the redesigned layouts. The honest reading is
in the trade-off above: the shelf change removed the crowding that
broke the coverage matcher, and the detector itself is unchanged —
on a dense 3.04 m shelf the 20% result would reproduce. Slice 2's
≥90% bar is cleared as measured; any claim about the detector
generalising to denser shelves would need a new measurement, not
this one.
