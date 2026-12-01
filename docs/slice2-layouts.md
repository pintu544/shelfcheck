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
| aisle-3-shelf-b | 18 | 3 | Dense; L2 holds 10 cartons at 0.30 m spacing |
| aisle-3-shelf-c | 15 | 4 | Introduces the flaps-out box (SKU-D) |
| aisle-4-shelf-a | 16 | 5 | All sizes + both box assets |
| aisle-5-shelf-a | 14 | 6 | Widest SKU spread |

SKU visuals: A/B/C = open carton box at scales 0.85 / 1.0 / 1.25;
D/E/F = generic box (flaps out) at the same scales. No two SKUs share
asset + scale.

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

## Open risk for T-2.3

The 0.30 m spacing on shelf-b level 2 assumes the carton assets are
≤ ~0.30 m wide at scale 1.0. The asset AABB is not in the catalog data
I have; the scene build (T-2.3) must measure the placed twins and, if
they overlap, widen the spacing (fixture update with a note) rather
than ship interpenetrating cartons.
