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
  `width_m` (3.04), `depth_m` (0.5), `level_z_m` (carton centre height
  per level: L1 0.42 m, L2 1.02 m — as observed in the assistant-built
  scratch scene, T-2.1).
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
- Same-level cartons ≥ 0.28 m apart centre-to-centre (no overlaps in
  the sim).

## The five layouts

| Layout | Cartons | SKUs | Notes |
|---|---|---|---|
| aisle-3-shelf-a | 12 | 3 | Sparse baseline, wide spacing |
| aisle-3-shelf-b | 18 | 3 | Dense; level 2 holds 10 cartons at 0.30 m spacing |
| aisle-3-shelf-c | 15 | 4 | Introduces the flaps-out box (SKU-D) |
| aisle-4-shelf-a | 16 | 5 | All three sizes + both box assets |
| aisle-5-shelf-a | 14 | 6 | Widest SKU spread, fewest per SKU |

SKU visuals: SKU-A/B/C are the open carton box at scales 0.85 / 1.0 /
1.25 (small / medium / large); SKU-D/E/F are the generic box (flaps
out) at the same three scales. Two SKUs never share asset + scale, so
every SKU looks different in the sim.

## History note

`aisle-3-shelf-b.json` predates this slice (repo scaffold, T-1.2). Its
scaffold form used normalised x/y and hand-assigned zones that did not
match the x thirds. It was rewritten in Slice 2 to this contract
(metre coordinates, derived zones, SKU asset/scale fields); carton ids,
SKU assignments and counts (8/6/4) are unchanged.
