# Slice 2 — YOLO detection findings (T-2.3)

Date: 1 Dec 2026. Question: can off-the-shelf YOLO detect the cartons in
the MuJoCo render well enough to count them? Short answer: **yes, but
only after two scene fixes and with a coverage matcher** — the raw
YOLO-as-specified path (YOLOE "cardboard carton", conf 0.25, brown
shelf, high camera) found 0 of 12.

## The pipeline is proven on real photos

Sanity check (1 Dec 2026): YOLO26n on ultralytics `bus.jpg` found the
bus (0.88) + 4 people; YOLOE with prompt "bus" found 1. The install,
the weights and the predict path are all fine. The failure is the
**synthetic-render domain gap**: flat-shaded, textureless tan boxes on
a brown shelf, dark scene.

## What was tried (all on aisle-3-shelf-a, 12 cartons, 2 levels)

| # | Change | Result (detections / 12 cartons) |
|---|--------|----------------------------------|
| 1 | YOLOE-11s-seg, prompt "cardboard carton", conf 0.25, raw frame, camera (0,-1.8,1.3) yaw=180 | 0 |
| 2 | Same, prompts "box"/"carton"/"package", conf 0.25 and 0.10 | 0 |
| 3 | YOLO26n, conf 0.10 | 0 |
| 4 | CLAHE + brightness (alpha 1.4, beta 20), prompt "box" | 2 |
| 5 | Multi-prompt set_classes, conf 0.05, enhanced | 4 |
| 6 | Crop + 2x upscale of the shelf band | 0 |
| 7 | YOLOE-11m-seg (bigger model), enhanced | 1 |
| 8 | YOLO26m, enhanced | 0 |
| 9 | Cloud YOLO (cw.models.load "yoloe-11s-seg.pt"), conf 0.10 | 0 |
| 10 | Per-level head-on cameras (z=0.6 / 1.15, y=-2.2), enhanced | L1: 0, L2: 7 |
| 11 | Same, z=0.5 / 1.1, y=-2.6, enhanced | L1: 0, L2: 3 |
| 12 | **Light-grey shelf (#e5e7eb, was wood brown #a16207), camera (0,-2.2,1.15) yaw=90, enhanced** | **15-18 raw, 12/12 cartons covered** |

Bigger models are *worse* (rows 7-8): they are more confident these
are not boxes. The cloud model is the same weights as local (row 9).
Model scaling is a dead end for this render; the scene is the lever.

## Why the brown shelf failed

The carton material is tan [0.72, 0.53, 0.32] and the shelf was wood
brown #a16207 — the same hue family, close saturation and value, so
the cartons had almost no edge contrast against the boards. The
light-grey boards give the tan boxes a strong outline. (Twin colour
cannot be set per carton: TwinCreateSchema has no colour/material
field — only primitives take a `color` parameter.)

## Why the camera pose matters

- Identity rotation faces **+X**, not +Y. yaw=90 faces the shelf;
  yaw=180 faces away (verified: a (0,-2.5,0.9) yaw=180 frame shows
  only ground + void). `edit_rotation`/`edit_position` mid-sim do NOT
  change the running sim's view — set the pose BEFORE
  `affect("simulation")`.
- The high camera (z=1.3) looks down too steeply: the upper level's
  cartons hide in the dark band under the shelf top. The count pose
  (0, -2.2, 1.15) yaw=90 sees both rows: upper row face-on, lower row
  from above (their open tops are what YOLO recognises).
- `get_frame(format="numpy")` returns **BGR** — save as
  `frame[:, :, ::-1]` or the colours swap (brown shelf renders blue).

## Why a coverage matcher, not order-pairing

YOLO splits and merges boxes on this render: one carton can produce
two boxes (top flap + body, low IoU between them) and two adjacent
cartons can produce one box. Left-right order-pairing cascades a
single miss into wrong SKUs. The count loop (`robot/count_loop.py`)
instead predicts each fixture carton's pixel interval from a
calibrated linear map (`pixel_x = 216.2 * world_X + 317.8`, 9-point
least-squares fit on a reference frame, max residual 6.6 px) and
counts a carton when ANY detection overlaps its interval by >= 40%
in the right row band (y-centre < 256 -> level 2, >= 256 -> level 1).
A split still counts the carton once; a merge counts both cartons it
spans; a false positive (table/arm) covers no carton and is ignored.

## Measured result (T-2.3, aisle-3-shelf-a)

`robot/count_loop.py --layout aisle-3-shelf-a`, 1 Dec 2026
(evidence `docs/slice2-count-aisle-3-shelf-a-20261201T041246Z.json`):
frame 0 (pan-left): 16 detections, 12/12 cartons covered;
frame 1 (pan-centre): 15 detections, 12/12;
frame 2 (pan-right): 15 detections, 12/12.
Counted SKU-A 6 / SKU-B 4 / SKU-C 2 = expected. **EXACT.**

## Accuracy harness — two runs, both 1/5 = 20% (BELOW the 90% target)

`robot/accuracy.py` (T-2.5) runs all 5 layouts end-to-end.

**Run 1** (`docs/slice2-accuracy-20261201T041927Z.json`): 1/5 exact.
shelf-a exact (12/12); shelf-b mismatch (8/18 — level 1 entirely
missed); shelf-c / shelf-4a / shelf-5a ERROR — the sim refused to
start (`Mujoco simulation is not enabled for: C-008, C-015…`, HTTP
400). Root cause: the `generic-box` asset is Playground-only (see
"Asset change" in `docs/slice2-layouts.md`). Fixed by moving D/E/F
to `open-carton-box`; the 3 scenes were rebuilt.

**Run 2** (`docs/slice2-accuracy-20261201T043248Z.json`): 1/5 exact.
shelf-a exact (12/12); shelf-b 6/18; shelf-c 11/15; shelf-4a 15/16;
shelf-5a 12/14. Total 56/75 cartons counted. Misses: 19 cartons, of
which 14 are level 1 and 5 are level 2 — the lower row is the
systematic gap (shelf-b missed all 8 of its level-1 cartons; shelf-c
missed 4/7; shelf-5a missed 2/7; shelf-4a missed 1, and it was level
2). Detection is also nondeterministic run to run: shelf-b counted
8/18 in run 1 and 6/18 in run 2, and re-running YOLO on a saved JPEG
frame gives 2 boxes where the live run gave 6 — the lower-row
confidences hover at ~0.04-0.06, so tiny pixel changes flip them.

## Fixes attempted for the lower row (all documented, none sufficient)

- **Threshold:** 0.25 -> 0.05 (best); 0.03 tested — same boxes. The
  model does not fire on the lower row at all, so the threshold is
  not the binding constraint.
- **Class prompt:** single "cardboard carton" -> 5-prompt multi-class
  (helped on the upper row). No further prompt variant tried — the
  prompts already cover box/carton/open-box synonyms.
- **Scene spacing / colour:** brown shelf -> light-grey boards (the
  biggest win: 0-4 -> 15-18 raw boxes). Wider carton gaps are NOT
  possible on the dense layouts: shelf-b level 2 is already at the
  packing limit (10 cartons, ~0.015 m gaps, shelf 3.04 m).
- **Camera poses:** high (z=1.3), count (z=1.15), mid (z=0.9), low
  (z=0.7 / 0.6 / 0.55 / 0.5), near (y=-1.8/-1.9/-2.0), far (y=-2.6),
  per-level head-on — the count pose (0,-2.2,1.15) yaw=90 is best;
  the low pose (0,-2.2,0.55) found 1 box on shelf-b. No pose fixes
  the lower row.
- **Model:** YOLOE-11m and YOLO26m are worse than YOLOE-11s; the
  platform-hosted cloud YOLOE is the same weights and also finds 0.
- **Asset:** generic-box -> open-carton-box (unblocked 3 layouts'
  sims; detection unchanged).
- **Matcher:** coverage matching (not order-pairing) — made shelf-a
  exact and prevents one miss from cascading into wrong SKUs, but
  it cannot count a carton YOLO never fires on.

## Conclusion (honest, not fitted)

The YOLO count loop is **exact on the sparse layout (shelf-a, 12/12)
and unreliable on dense layouts**: measured accuracy 20% (1/5) in two
harness runs, against a 90% target. The claim is NOT adjusted — the
number is what the harness measured. The residual blocker is YOLO's
domain gap on the lower (shadowed) row of dense shelves: a
photo-trained detector at conf ~0.05 does not fire reliably on
flat-shaded synthetic cartons in shadow, at any tested pose,
threshold or prompt.

Candidate follow-ups (NOT attempted in Slice 2 — need a decision):
(a) fine-tune YOLO on sim renders with auto-labels projected from
the fixture (the honest YOLO fix; needs the camera projection
calibrated and ~50-100 labelled frames); (b) a classical-CV
detector for the lower row (colour/edge segmentation on this
controlled scene — deterministic, but a method change from YOLO);
(c) a wider shelf (4 bays) so dense layouts have real gaps — a
fixture + scene redesign, not a tweak.

## Open risks

- The map (`216.2`, `317.8`, band split `256`) is calibrated for the
  count pose (0,-2.2,1.15) at 640 px width only. A different pose or
  frame size needs recalibration (the constants live in
  `robot/count_loop.py` with this note).
- Detection counts vary run to run (15-18 raw boxes for the same
  pose), but the *coverage* was 12/12 in all three frames of the
  T-2.3 run. T-2.5 (all 5 layouts) is the real stability test,
  especially the generic-box SKUs (D/E/F), which YOLO has not seen
  yet — the open-carton asset is the only one tested so far.
- If a layout falls short, the sanctioned fixes are: confidence
  threshold, class prompt, scene spacing (wider carton gaps). A
  fine-tuned YOLO (trained on sim renders with auto-labels from the
  fixture) is the heavier fallback, not attempted in Slice 2.
