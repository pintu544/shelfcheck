import contextlib, io, json, os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare
from compare import compare_counts, format_exception, load_stock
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

    def run_full_compare(self,counted,seen_ids,stock):
        """compare_layout end-to-end in a temp repo: real Shelf A fixture,
        synthetic count evidence + stock list, stdout captured. Evidence
        JSON lands in the temp docs/, never the committed docs/."""
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp,"fixtures","layouts"))
            os.makedirs(os.path.join(tmp,"docs"))
            shutil.copy(os.path.join(REPO,"fixtures","layouts","aisle-3-shelf-a.json"),
                        os.path.join(tmp,"fixtures","layouts"))
            count_path=os.path.join(tmp,"slice2-count-aisle-3-shelf-a-20261217T000000Z.json")
            with open(count_path,"w") as f:
                json.dump({"layout_id":"aisle-3-shelf-a","counted":counted,
                           "cartons_seen":seen_ids,
                           "frames":[{"raw_frame":"frame-p0-0.jpg"}],
                           "environment_uuid":"test"},f)
            stock_path=os.path.join(tmp,"stock.json")
            with open(stock_path,"w") as f: json.dump({"stock":stock},f)
            out=io.StringIO()
            with mock.patch.object(compare,"REPO",tmp), contextlib.redirect_stdout(out):
                result=compare.compare_layout("aisle-3-shelf-a",count_path,stock_path)
            with open(result["evidence_path"]) as f: evidence=json.load(f)
            return result,evidence,out.getvalue()

    def all_carton_ids(self):
        with open(os.path.join(REPO,"fixtures","layouts","aisle-3-shelf-a.json")) as f:
            return [c["id"] for c in json.load(f)["cartons"]]

    def test_full_compare_discrepant_stock_no_crash(self):
        # Regression: summary printing assumed every exception had a
        # carton_id; a stock-variance exception (first real mismatch)
        # crashed with KeyError after the evidence JSON was written.
        # Shelf counted exactly (6/4/2, all cartons seen) vs a stock
        # list saying one more SKU-A: exactly one variance exception.
        result,evidence,stdout=self.run_full_compare(
            {"SKU-A":6,"SKU-B":4,"SKU-C":2},self.all_carton_ids(),
            {"SKU-A":7,"SKU-B":4,"SKU-C":2})
        self.assertEqual(result["status"],"FAIL")
        self.assertEqual(result["mismatch_kind"],"missing")
        self.assertEqual(len(result["exceptions"]),1)
        exc=result["exceptions"][0]
        self.assertNotIn("carton_id",exc)
        self.assertEqual((exc["sku"],exc["expected"],exc["counted"],exc["variance"]),
                         ("SKU-A",7,6,-1))
        self.assertEqual(evidence["exceptions"],result["exceptions"])
        self.assertIn("EXCEPTION SKU-A stock variance: expected 7, counted 6, variance -1",stdout)
        self.assertIn("evidence written to",stdout)

    def test_full_compare_both_exception_kinds_print(self):
        # One carton not detected AND a stock variance in the same run:
        # both exception shapes must print without crashing.
        seen=[cid for cid in self.all_carton_ids() if cid!="C-001"]
        result,evidence,stdout=self.run_full_compare(
            {"SKU-A":5,"SKU-B":4,"SKU-C":2},seen,
            {"SKU-A":7,"SKU-B":4,"SKU-C":2})
        self.assertEqual(result["status"],"FAIL")
        kinds=["carton" if "carton_id" in e else "variance" for e in result["exceptions"]]
        self.assertEqual(kinds,["carton","variance"])
        self.assertIn("EXCEPTION C-001 (SKU-A,",stdout)
        self.assertIn("EXCEPTION SKU-A stock variance: expected 7, counted 5, variance -2",stdout)

    def test_format_exception_both_kinds(self):
        self.assertEqual(
            format_exception({"carton_id":"C-001","sku":"SKU-A","level":1,
                              "zone":"left","reason":"not detected"}),
            "C-001 (SKU-A, L1 left): not detected")
        self.assertEqual(
            format_exception({"sku":"SKU-B","expected":4,"counted":5,
                              "variance":1,"reason":"stock variance"}),
            "SKU-B stock variance: expected 4, counted 5, variance +1: stock variance")
if __name__=="__main__": unittest.main()
