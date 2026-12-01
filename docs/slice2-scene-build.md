# Slice 2 — scene build (T-2.3, part 1)

Code-defined scene for one layout: `robot/build_scene.py` builds one
environment per layout (`shelfcheck-<layoutId>`) with ground + shelf +
arm table primitives, the SO-101 arm, a static standard camera, and one
carton twin per fixture carton. First layout built and geometry-verified:
`aisle-3-shelf-a` (12 cartons). Current environment (after the 1 Dec
2026 rebuild — light-grey shelf, yaw=90 camera):
`e750ffbf-25e7-4121-ad3e-021e75c13bec` (the original env
`19169a5f-8ae6-4905-b00d-d6b0568d2d6d` was deleted by the rebuild).

Evidence: `docs/slice2-scene-build-aisle-3-shelf-a-<ts>.json`
(two files — see "attempt 1" below; the first is the superseded
wrong-geometry build, kept as a record, never overwritten, L-1).

## Verified geometry (read back from the server)

- Shelf: bbox X −1.52..1.52, Y −0.9..−0.4, Z 0.10..1.30 — 3.04 × 0.5 × 1.2 m,
  boards with tops at 0.42 / 1.02 m (matches `level_z_m`).
- Arm table: bbox X 0.8..1.6, Y −0.3..0.3, Z 0.10..0.85 — top at 0.85 m,
  arm base sits on it at (1.2, 0.0, 0.85).
- Ground: 6 × 6 m, Z 0..0.1.
- Arm twin `so101-arm` (uuid `6ffef917-0b5f-4d11-9e91-50357969156e`),
  camera twin `shelf-camera` (uuid `c730b4fb-181f-4133-bb16-f7aaa4411f5c`,
  sensors `['rgb']`), 12 carton twins at fixture positions.

`build_scene.py` asserts this geometry after every build
(`verify_geometry`) and fails loudly on mismatch — the server silently
falls back to template defaults on bad input, so a read-back check is
the only guard.

## Attempt 1 — wrong geometry (env `f808cc41-…`, deleted)

Two silent-default traps, both found by reading the created primitives
back instead of trusting the 200 response:

1. **Unknown parameter keys are dropped.** I passed
   `parameters={"size": {"x": 3.04, "y": 0.5, "z": 1.2}}`; the server
   ignored it and built the template defaults (shelf 1.84 × 0.35 × 1.4 m,
   4 levels; table 1.8 × 0.8 × 0.85 m; ground 100 × 100 m). The real
   parameter names come from the assistant-built scratch scene (T-2.1):
   shelf `{bays: 3, levels: 2, bay_width: 1.0, level_height: 0.6,
   depth: 0.5, post_width: 0.04}`, table `{width: 0.8, depth: 0.6,
   height: 0.75, top_thickness: 0.08, leg_width: 0.06}`, ground
   `{width: 6.0, depth: 6.0, thickness: 0.1}` (plus colour/material).
2. **A plain-dict `position` serialises to null.** The generated
   `Position` anyOf model drops a dict passed through the parent
   schema's validation (`to_dict()` returns `position: None`), so the
   server placed everything at the origin. Fix: pass a `Position`
   instance built from a positional dict arg —
   `Position({"x": 0.0, "y": -0.65, "z": 0.7})` — which serialises
   correctly (verified by `to_dict()` before the rebuild).

Attempt 2 then placed the shelf at the origin in Z: `position` is the
primitive **centre**, not the bottom anchor (the stored `position` of
the assistant's rack is (0, −0.65, 0.7); `compiled.pose.position` is
the bottom, (0, −0.65, 0.1)). Centres used: shelf (0, −0.65, 0.7),
table (1.2, 0, 0.475), ground (0, 0, 0.05).

## Carton placement

One twin per fixture carton via `Scene.add_twin_centered`, name = carton
id (distinct names are required — `client.twin()` reuses a twin with the
same asset UUID + name), `fixed_base=True`, centre z = carton bottom +
height·scale/2, asset bounds open-carton
((−0.16,−0.115,0),(0.16,0.115,0.13)) / generic
((−0.21,−0.16,0),(0.21,0.16,0.26)). The twin's stored `position_z` is
the asset origin (bottom-face centre), not the geometric centre —
`add_twin_centered` subtracts the scaled local centre, so a carton
whose centre was requested at bottom + height/2 is stored at exactly
the board top (0.42 / 1.02). Verified independently after the build:
all 12 carton twins match fixture position (bottom on board) and scale
with 0 mismatches. Re-running reuses the environment
and matching twins; `--rebuild` deletes the environment first.

## Rebuild 1 Dec 2026 — light-grey shelf + yaw=90 camera (env `e750ffbf-…`)

The brown shelf made YOLO detection fail (0-4 of 12 cartons; see
`docs/slice2-yolo-detection.md`): the tan cartons share the brown
shelf's hue family. `build_scene.py` now builds the shelf with light-
grey boards (`#e5e7eb`, was wood brown `#a16207`) and creates the
camera with yaw=90 baked in (`orientation` quaternion
`(0, 0, 0.70710678, 0.70710678)` — identity faces +X, yaw=90 faces the
shelf; verified empirically, see the YOLO doc). The aisle-3-shelf-a
scene was rebuilt with `--rebuild` (old env `19169a5f-…` deleted, new
env `e750ffbf-25e7-4121-ad3e-021e75c13bec`; evidence
`docs/slice2-scene-build-aisle-3-shelf-a-20261201T040243Z.json`).
Geometry re-verified after the rebuild (same bboxes as above); the
count loop runs against the new env.

Two API robustness fixes landed in `build_scene.py` during the rebuild:

- **Stale list entries.** `environments.list()` can return an env that
  was already deleted server-side (its GET then 404s). `build()` now
  verifies a found env with a GET and treats a 404 as "absent".
- **Create/read propagation delay.** A freshly created env can 404 on
  GET for a few seconds, and a freshly created primitive's `compiled`
  bbox can be empty on first read (this made one rebuild fail
  `verify_geometry` spuriously, then pass on re-run). Both reads now
  poll with backoff (up to ~30 s) before giving up.

## Camera facing — resolved

- The static camera at (0, −1.8, 1.3) with yaw=90 faces the shelf.
  The count loop repositions it to the calibrated count pose
  (0, −2.2, 1.15) yaw=90 before starting the sim (see
  `robot/count_loop.py`).
- Arm occlusion: confirmed a non-issue — the arm sits behind the
  shelf and never blocks a carton in any count frame.
