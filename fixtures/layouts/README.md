# Seeded shelf layouts — the Layout contract

One JSON file per layout. The fixture is the ground truth **and** the
scene definition (T-2.1 decision: the code-defined scene is built from
these files, so a layout that validates here is exactly what the sim
shows). The compare engine (T-2.4) reads the same file for the expected
list — ground truth is exact by construction.

## Fields

- `layoutId` — must equal the filename stem.
- `name`, `description` — human-readable; the description notes the
  layout's difficulty (spacing, SKU spread).
- `shelf` — `levels` (2), `zonesPerLevel` (`left`, `centre`, `right`),
  `width_m` (3.04), `depth_m` (0.5), `height_m` (1.30),
  `level_z_m` (carton **bottom** height per level — the shelf board top:
  L1 0.42 m, L2 1.02 m, as measured in the assistant-built scratch
  scene, T-2.1).
- `skus[]` — `sku`, `label`, `size_class` (`small`/`medium`/`large`),
  `asset` (catalog id), `scale` (per-axis factor on the asset),
  `expectedQty`.
- `cartons[]` — `id` (`C-001`…), `level`, `sku`, `x`, `y`, `zone`.
  `x`/`y` are **metres in the shelf frame**: x right from the shelf's
  left edge (0..3.04), y back from the shelf's front face (0..0.5).
  World mapping: X = −1.52 + x, Y = −0.90 + y, Z = `level_z_m[level]`.

## Rules (enforced by `robot/layouts.py validate`)

- 12–24 cartons, 3–6 SKUs per layout.
- Carton ids unique; every carton's `sku` exists in `skus`.
- Placed cartons per SKU == `expectedQty` (fixture cannot disagree
  with itself).
- `zone` must equal the zone derived from `x` (thirds of the width) —
  the count loop assigns a detection's zone from its bbox the same way.
- Same-level cartons must not interpenetrate: the required centre gap
  is (width₁ + width₂) / 2 + 0.01 m, with widths from the asset's native
  size × the SKU scale (open carton 0.32 m — `robot/layouts.py`
  `ASSET_DIMS_M`). Cartons must fit on the shelf
  (no overhang in x/y) and under the shelf top (1.30 m).

## The five layouts

| Layout | Cartons | SKUs | Notes |
|---|---|---|---|
| aisle-3-shelf-a | 12 | 3 | Sparse baseline, wide spacing |
| aisle-3-shelf-b | 18 | 3 | Dense; level 2 holds 10 cartons (width-aware spacing) |
| aisle-3-shelf-c | 15 | 4 | Introduces the 4th SKU (SKU-D) |
| aisle-4-shelf-a | 16 | 5 | All three sizes + 5 SKUs |
| aisle-5-shelf-a | 14 | 6 | Widest SKU spread, fewest per SKU |

SKU visuals: all six SKUs are the open carton box, distinguished by
scale — A/B/C at 0.75 / 0.9 / 1.05 (small / medium / large) and
D/E/F at 0.6 / 0.7 / 0.85. Two SKUs never share asset + scale.
Scales were set from the measured asset size (open carton
32 × 23 × 13 cm) so the widest neighbours still fit the 3.04 m shelf
— see `docs/slice2-layouts.md`.

**Asset change, 1 Dec 2026 (accuracy harness):** D/E/F were originally
the `cyberwave/generic-box` asset ("flaps out"). That asset is
Playground-only (`supported_simulation_backends: ['playground']`) — a
MuJoCo sim refuses to start in any environment containing one
(`Mujoco simulation is not enabled for: C-008…`, HTTP 400), which
blocked 3 of 5 layouts in the first harness run. The catalog has no
other MuJoCo-enabled box asset (searched box/carton/cardboard/crate/
package — only `open-carton-box` lists `mujoco`), so D/E/F moved to
`open-carton-box` at their existing scales. Their physical sizes
shrank (e.g. D is now 0.192 m wide, not 0.252 m); the counts, SKUs,
positions and zones are unchanged, and all 5 fixtures still validate.

## History note

`aisle-3-shelf-b.json` predates this slice (repo scaffold, T-1.2). Its
scaffold form used normalised x/y and hand-assigned zones that did not
match the x thirds. It was rewritten in Slice 2 to this contract
(metre coordinates, derived zones, SKU asset/scale fields); carton ids,
SKU assignments and counts (8/6/4) are unchanged.
