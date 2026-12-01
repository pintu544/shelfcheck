# Slice 2 — accuracy harness

Run: 20261201T043248Z UTC. Target: >= 90% layouts counted exactly.

| Layout | Cartons | Expected | Counted | Status |
|--------|--------:|---------:|--------:|--------|
| aisle-3-shelf-a | 12 | 12 | 12 | exact |
| aisle-3-shelf-b | 18 | 18 | 6 | mismatch |
| aisle-3-shelf-c | 15 | 15 | 11 | mismatch |
| aisle-4-shelf-a | 16 | 16 | 15 | mismatch |
| aisle-5-shelf-a | 14 | 14 | 12 | mismatch |

**Accuracy: 1/5 = 20%** — BELOW TARGET.

- aisle-3-shelf-b: mismatch (stage: count/compare) — missed: ['C-001', 'C-002', 'C-003', 'C-004', 'C-005', 'C-006', 'C-007', 'C-008', 'C-010', 'C-011', 'C-014', 'C-015']
  - C-001 (SKU-A, L1 left)
  - C-002 (SKU-A, L1 left)
  - C-003 (SKU-A, L1 left)
  - C-004 (SKU-A, L1 left)
  - C-005 (SKU-A, L1 centre)
  - C-006 (SKU-B, L1 centre)
  - C-007 (SKU-B, L1 centre)
  - C-008 (SKU-C, L1 right)
  - C-010 (SKU-A, L2 left)
  - C-011 (SKU-A, L2 left)
  - C-014 (SKU-B, L2 centre)
  - C-015 (SKU-B, L2 centre)
- aisle-3-shelf-c: mismatch (stage: count/compare) — missed: ['C-003', 'C-005', 'C-006', 'C-007']
  - C-003 (SKU-A, L1 left)
  - C-005 (SKU-B, L1 centre)
  - C-006 (SKU-C, L1 centre)
  - C-007 (SKU-C, L1 centre)
- aisle-4-shelf-a: mismatch (stage: count/compare) — missed: ['C-012']
  - C-012 (SKU-B, L2 left)
- aisle-5-shelf-a: mismatch (stage: count/compare) — missed: ['C-004', 'C-006']
  - C-004 (SKU-B, L1 left)
  - C-006 (SKU-D, L1 centre)

Detail: `docs/slice2-accuracy-20261201T043248Z.json`.