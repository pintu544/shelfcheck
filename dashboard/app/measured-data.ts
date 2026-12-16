// System quantities: measured 1 Dec vs layout fixtures; fixtures/stock/
// (added 16 Dec) mirrors those quantities as the separate stock list.
// Item labels: fixtures/layouts/<id>.json.
// Counted quantities: docs/slice2-compare-<id>-<compareTimestamp>.json (1 Dec 2026).
export const measuredLayouts = [
  {
    id: "aisle-3-shelf-a",
    name: "Aisle 3 — Shelf A",
    compareTimestamp: "20261201T055008Z",
    rows: [
      { sku: "SKU-A", item: "Small carton", expected: 6, counted: 6 },
      { sku: "SKU-B", item: "Medium carton", expected: 4, counted: 4 },
      { sku: "SKU-C", item: "Large carton", expected: 2, counted: 2 },
    ],
  },
  {
    id: "aisle-3-shelf-b",
    name: "Aisle 3 — Shelf B",
    compareTimestamp: "20261201T055200Z",
    rows: [
      { sku: "SKU-A", item: "Small carton", expected: 8, counted: 8 },
      { sku: "SKU-B", item: "Medium carton", expected: 6, counted: 6 },
      { sku: "SKU-C", item: "Large carton", expected: 4, counted: 4 },
    ],
  },
  {
    id: "aisle-3-shelf-c",
    name: "Aisle 3 — Shelf C",
    compareTimestamp: "20261201T055345Z",
    rows: [
      { sku: "SKU-A", item: "Small carton", expected: 6, counted: 6 },
      { sku: "SKU-B", item: "Medium carton", expected: 4, counted: 4 },
      { sku: "SKU-C", item: "Large carton", expected: 3, counted: 3 },
      { sku: "SKU-D", item: "Small carton", expected: 2, counted: 2 },
    ],
  },
  {
    id: "aisle-4-shelf-a",
    name: "Aisle 4 — Shelf A",
    compareTimestamp: "20261201T055532Z",
    rows: [
      { sku: "SKU-A", item: "Small carton", expected: 5, counted: 5 },
      { sku: "SKU-B", item: "Medium carton", expected: 4, counted: 4 },
      { sku: "SKU-C", item: "Large carton", expected: 3, counted: 3 },
      { sku: "SKU-D", item: "Small carton", expected: 2, counted: 2 },
      { sku: "SKU-E", item: "Medium carton", expected: 2, counted: 2 },
    ],
  },
  {
    id: "aisle-5-shelf-a",
    name: "Aisle 5 — Shelf A",
    compareTimestamp: "20261201T055716Z",
    rows: [
      { sku: "SKU-A", item: "Small carton", expected: 4, counted: 4 },
      { sku: "SKU-B", item: "Medium carton", expected: 3, counted: 3 },
      { sku: "SKU-C", item: "Large carton", expected: 2, counted: 2 },
      { sku: "SKU-D", item: "Small carton", expected: 2, counted: 2 },
      { sku: "SKU-E", item: "Medium carton", expected: 2, counted: 2 },
      { sku: "SKU-F", item: "Large carton", expected: 1, counted: 1 },
    ],
  },
] as const;

export const measuredDate = "1 Dec 2026";

export const measuredTotals = measuredLayouts.reduce(
  (totals, layout) => {
    const discrepancies = layout.rows.filter((row) => row.counted !== row.expected).length;
    return {
      expected: totals.expected + layout.rows.reduce((sum, row) => sum + row.expected, 0),
      counted: totals.counted + layout.rows.reduce((sum, row) => sum + row.counted, 0),
      discrepancies: totals.discrepancies + discrepancies,
      exact: totals.exact + Number(discrepancies === 0),
    };
  },
  { expected: 0, counted: 0, discrepancies: 0, exact: 0 },
);

export function formatCompareTime(timestamp: string) {
  const hours = timestamp.slice(9, 11);
  const minutes = timestamp.slice(11, 13);
  const seconds = timestamp.slice(13, 15);
  return `${hours}:${minutes}:${seconds}`;
}

export const offlineMessage =
  `Robot loop not connected to hosted dashboard — showing last measured run (${measuredDate}). Live audit needs ROBOT_SCAN_URL set to a reachable robot loop.`;
