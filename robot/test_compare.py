import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare import compare_counts, load_stock
REPO=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class TestCompare(unittest.TestCase):
    def scenario(self,name):
        with open(os.path.join(REPO,"fixtures","scenarios",f"{name}.json")) as f: d=json.load(f)
        return compare_counts(d["stock"],d["counted"])
    def test_stock_separate_file(self):
        self.assertEqual(load_stock("aisle-3-shelf-a"),{"SKU-A":6,"SKU-B":4,"SKU-C":2})
    def test_match(self): self.assertEqual(compare_counts({"A":2},{"A":2})["kind"],"match")
    def test_missing(self):
        r=self.scenario("missing"); self.assertEqual(r["kind"],"missing")
        self.assertEqual(r["exceptions"][0]["variance"],-1)
    def test_extra(self):
        r=self.scenario("extra"); self.assertEqual(r["kind"],"extra")
        self.assertEqual(r["exceptions"][0]["variance"],1)
    def test_swapped(self):
        r=self.scenario("swapped"); self.assertEqual(r["kind"],"swapped")
        self.assertEqual(len(r["exceptions"]),2)
    def test_unbalanced_is_mixed_not_swapped(self):
        self.assertEqual(compare_counts({"A":6,"B":4},{"A":3,"B":5})["kind"],"mixed")
    def test_zero_vs_absent_is_match(self):
        self.assertEqual(compare_counts({"A":2,"B":0},{"A":2})["kind"],"match")
if __name__=="__main__": unittest.main()
