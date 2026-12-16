// Synthetic scripted test cases (copies of fixtures/scenarios/*.json,
// expected = fixtures/stock/aisle-3-shelf-a.json). Not robot-counted;
// compare.py logic is unit-tested in robot/test_compare.py.
export const stockScenarios = [
  { id:"missing", label:"Missing carton", note:"One SKU-A carton missing from shelf", rows:[
    {sku:"SKU-A",expected:6,counted:5},{sku:"SKU-B",expected:4,counted:4},{sku:"SKU-C",expected:2,counted:2}]},
  { id:"extra", label:"Extra carton", note:"One extra SKU-B carton on shelf", rows:[
    {sku:"SKU-A",expected:6,counted:6},{sku:"SKU-B",expected:4,counted:5},{sku:"SKU-C",expected:2,counted:2}]},
  { id:"swapped", label:"Swapped carton", note:"SKU-A replaced by SKU-B", rows:[
    {sku:"SKU-A",expected:6,counted:5},{sku:"SKU-B",expected:4,counted:5},{sku:"SKU-C",expected:2,counted:2}]},
] as const;
