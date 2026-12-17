# Slice 2 — seeded layout fixtures (T-2.2)

Date: **1 Dec 2026**. All 5 layouts validate with no sim running:

```
PASS fixtures/layouts/aisle-3-shelf-a.json (12 cartons, 3 SKUs)
PASS fixtures/layouts/aisle-3-shelf-b.json (18 cartons, 3 SKUs)
PASS fixtures/layouts/aisle-3-shelf-c.json (15 cartons, 4 SKUs)
PASS fixtures/layouts/aisle-4-shelf-a.json (16 cartons, 5 SKUs)
PASS fixtures/layouts/aisle-5-shelf-a.json (14 cartons, 6 SKUs)
```

Command: `robot/.venv/bin/python robot/layouts.py validate
fixtures/layouts/*.json` (exit 0).

## Contract (canonical — see `fixtures/layouts/README.md`)

The scaffold fixture's shape was kept, but the contract is now written
down and enforced, because T-2.1 made the fixture the scene definition:
`robot/layouts.py` is the loader + validator + shelf-frame mapping, with
no Cyberwave dependency. Coordinates are metres in the shelf frame
(x right from the left edge, y back from the front face, z from the
level table); zones are derived from x (thirds of the 3.04 m width) and
the validator enforces stored zone == derived zone, so the count loop's
bbox-based zone assignment agrees with the fixture by construction.

Differences from DESIGN.md's Layout sketch: the design wrote
`zones` / `expected` / `placement: [{sku, zone, count}]`, which has no
per-carton coordinates and cannot drive a scene build. The shipped
contract keeps the scaffold's per-carton `cartons[]` (with x/y/zone/
level) and `skus[]` with `expectedQty`, and adds per-SKU `asset` +
`scale` so the scene builder knows exactly what to place. The design's
intent (zones, expected list, placement ground truth) is unchanged —
only the field shapes moved to what the builder needs.

## The five layouts

| Layout | Cartons | SKUs | Notes |
|---|---|---|---|
| aisle-3-shelf-a | 12 | 3 | Sparse baseline |
| aisle-3-shelf-b | 18 | 3 | Dense; L2 holds 10 cartons (width-aware spacing) |
| aisle-3-shelf-c | 15 | 4 | Introduces the 4th SKU (SKU-D) |
| aisle-4-shelf-a | 16 | 5 | All sizes + 5 SKUs |
| aisle-5-shelf-a | 14 | 6 | Widest SKU spread |

SKU visuals: all six SKUs are the open carton box — A/B/C at scales
0.75 / 0.9 / 1.05, D/E/F at scales 0.6 / 0.7 / 0.85. No two SKUs share
asset + scale. (D/E/F were the generic box until 1 Dec 2026 — see
"Asset change" below.)

## Changes to the scaffold fixture

`aisle-3-shelf-b.json` (T-1.2 scaffold) was rewritten to this contract:
normalised x/y → metres, zones reassigned to the derived rule (10 of
18 changed — the scaffold's zones were hand-assigned and did not follow
x), SKU `asset`/`scale` fields added. Carton ids, SKU assignments and
counts (8/6/4) are unchanged. This is a contract alignment, not an
evidence change — the file is a fixture, not a run record.

## Validator negative check

A corrupted copy (wrong zone + two cartons 0.01 m apart) fails as
expected: zone mismatch and the 0.28 m spacing violation are both
reported, exit 1. The validator is not a rubber stamp.

## 4-bay redesign — T-2.7 fix pass (1 Dec 2026)

QA (T-2.6) measured accuracy 20% (1/5) vs the 90% target; the maintainer
chose the wider-shelf redesign over fine-tuning YOLO or a
classical-CV detector. The shelf is now **4.04 m wide, 4 bays**
(`shelf_array` bays 4 × bay_width 1.0 m; was 3 bays / 3.04 m), 2
levels, depth 0.5 m, height 1.3 m, level_z L1 0.42 / L2 1.02
unchanged. Zones are now **4 per level** (`left | centre-left |
centre-right | right` = quarters of the width).

Placement rule (new): cartons spread across the usable width with
0.12 m edge margins and **equal wall-to-wall gaps per level**.
Counts and SKUs are UNCHANGED (12/18/15/16/14 cartons;
3/3/4/5/6 SKUs; same per-SKU quantities, scales and left-to-right
order) — only x positions and zones moved.

| Layout | Gap L1 | Gap L2 | Was (densest) |
|--------|-------:|-------:|--------------:|
| aisle-3-shelf-a | 0.434 m | 0.434 m | ~0.26 m |
| aisle-3-shelf-b | 0.241 m | **0.102 m** | ~0.015 m |
| aisle-3-shelf-c | 0.234 m | 0.329 m | ~0.26 m |
| aisle-4-shelf-a | 0.250 m | 0.237 m | ~0.24 m |
| aisle-5-shelf-a | 0.332 m | 0.335 m | ~0.29 m |

All 5 re-validate PASS. The camera consequence: a 4.04 m shelf does
not fit the single count pose's frame (640 px ≈ 2.96 m of shelf),
so the count loop runs **two poses** (camera x −1.01 / +1.01 m, same
y −2.2, z 1.15, yaw 90) with a per-pose recalibrated pixel map — see
`docs/slice2-4bay-redesign.md`.

Trade-off (recorded in DESIGN.md): the redesign makes the layouts
easier to count (real gaps); it does NOT fix YOLO's lower-row
weakness.

## Asset change — generic-box is Playground-only (1 Dec 2026)

D/E/F were originally the `cyberwave/generic-box` asset. The accuracy
harness's first run proved it cannot simulate: a MuJoCo sim refuses
to start in any environment containing a generic-box twin
(`Mujoco simulation is not enabled for: C-008…`, HTTP 400), because
the asset lists only `['playground']` in
`supported_simulation_backends`. The catalog has no other
MuJoCo-enabled box asset, so D/E/F moved to `open-carton-box` at
their existing scales (0.6/0.7/0.85). Counts, SKUs, positions and
zones are unchanged; all 5 fixtures re-validated PASS. The generic-box
dims stay in `robot/layouts.py` `ASSET_DIMS_M` as a record (and
`build_scene.py` keeps its generic bounds) — nothing uses them now.

## Open risk for T-2.3 — CLOSED 1 Dec 2026 (asset sizes measured)

The 0.30 m spacing on shelf-b level 2 assumed the carton assets are
≤ ~0.30 m wide at scale 1.0. Measured from the catalog assets
(open-carton-box URDF: 32 × 23 × 13 cm, origin at the bottom face;
generic-box catalog description: 42 × 32 × 26 cm): at the original
scales (0.85/1.0/1.25) the widest cartons are 0.40 m (open) and
0.525 m (generic) — the fixtures **would have interpenetrated**.
Fixed before any scene build: scales are now 0.75/0.9/1.05 (open) and
0.6/0.7/0.85 (generic); placement is computed from widths
(`robot/layouts.py` `carton_dims_m`, width-aware spacing check with
0.01 m clearance + overhang/top checks). All 5 layouts re-validated
PASS. The shelf-b level-2 row (10 cartons) fits with ≥ 0.015 m
clearance per gap.
