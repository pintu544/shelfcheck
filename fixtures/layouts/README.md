# fixtures/layouts/ — seeded shelf layouts (ground truth)

Each file is one seeded shelf layout with known ground truth. The audit
compares what the robot counts against the `expected` list in the fixture —
accuracy is computed against this ground truth, never asserted.

## Layout contract

```json
{
  "layoutId": "aisle-3-shelf-b",
  "name": "Aisle 3 — Shelf B",
  "description": "Human-readable note on what this layout seeds.",
  "shelf": {
    "levels": 2,
    "zonesPerLevel": ["left", "centre", "right"]
  },
  "skus": [
    { "sku": "SKU-A", "label": "Small carton", "expectedQty": 8 }
  ],
  "cartons": [
    { "id": "C-001", "sku": "SKU-A", "level": 1, "zone": "left", "x": 0.12, "y": 0.30 }
  ]
}
```

- `layoutId` — unique, stable; a re-run on the same layout uses the same
  expected list every time.
- `shelf.levels` / `zonesPerLevel` — the zone grid. Counting dedupes by
  zone: a carton seen from two sweep waypoints counts once, keyed by its
  zone, not by the frame it appeared in.
- `skus[].expectedQty` — the expected count for that SKU; must equal the
  number of `cartons` entries with that `sku`.
- `cartons[]` — ground-truth placement. `x` / `y` are normalised positions
  inside the zone (0–1). The sim scene in Slice 2 is built from this
  placement, so ground truth is exact by construction.
- No real warehouse data: these are seeded fixtures only.

## Files

- `aisle-3-shelf-b.json` — example layout (18 cartons, 3 SKUs, 2 levels).
  The full set of 5 layouts lands in Slice 2 (T-2.2), each 12–24 cartons
  across 3–6 SKUs.
