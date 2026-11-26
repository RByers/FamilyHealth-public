"""Offline tests for the SiPhox importer and fh.py's lab range logic."""
import csv
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures", "synthetic_siphox.csv")
sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "labs-import"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import siphox  # noqa: E402
import fh  # noqa: E402


class Parse(unittest.TestCase):
    def test_export(self):
        results, skipped, unknown = siphox.parse_export(FIX)
        got = {(stem, r["date"]): r for stem, r in results}
        self.assertEqual(len(results), 4)                    # empty cells are untested, not results
        hdl = got[("hdl-cholesterol", "2026-01-15")]
        self.assertEqual((hdl["value"], hdl["unit"], hdl["lab"]), ("38", "mg/dL", "SiPhox"))
        self.assertEqual(hdl["ranges"], "optimal 80-100; good 60-100; fair 40-100")
        self.assertEqual(got[("lipoprotein-a", "2025-03-02")]["ranges"], "good 0-30; fair 0-50")
        self.assertEqual(got[("estradiol", "2026-01-15")]["ranges"], "good 0-517")
        self.assertEqual(skipped, [("Body", "BMI", "2026-01-15", "23", "")])
        self.assertEqual(unknown, [])

    def test_unknown_marker(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.csv")
            with open(FIX) as f:
                text = f.read().replace("Lipoprotein (a)", "New Marker")
            with open(path, "w") as f:
                f.write(text)
            self.assertEqual(siphox.parse_export(path)[2], ["New Marker"])

    def test_not_siphox(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.csv")
            with open(path, "w") as f:
                f.write("a,b\n1,2\n3,4\n")
            with self.assertRaises(siphox.ExportError):
                siphox.parse_export(path)


class Import(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.results = siphox.parse_export(FIX)[0]

    def tearDown(self):
        shutil.rmtree(self.dir)

    def rows(self, stem):
        with open(os.path.join(self.dir, stem + ".csv"), newline="") as f:
            return list(csv.DictReader(f))

    def test_first_import_then_reimport(self):
        new, matched, conflicts = siphox.plan(self.results, self.dir)
        self.assertEqual((sum(map(len, new.values())), matched, conflicts), (4, 0, []))
        siphox.write(new, self.dir)
        self.assertEqual([r["date"] for r in self.rows("hdl-cholesterol")], ["2025-03-02", "2026-01-15"])
        new, matched, conflicts = siphox.plan(self.results, self.dir)
        self.assertEqual((new, matched, conflicts), ({}, 4, []))

    def test_only_new_dates_added(self):
        old = [r for r in self.results if r[1]["date"] == "2025-03-02"]
        siphox.write(siphox.plan(old, self.dir)[0], self.dir)
        new, matched, conflicts = siphox.plan(self.results, self.dir)
        self.assertEqual((sorted(new), matched, conflicts), (["estradiol", "hdl-cholesterol"], 2, []))

    def test_equal_numbers_match(self):
        siphox.write(siphox.plan(self.results, self.dir)[0], self.dir)
        changed = [(s, dict(r, value="38.0") if r["value"] == "38" else r) for s, r in self.results]
        self.assertEqual(siphox.plan(changed, self.dir)[2], [])

    def test_conflict(self):
        siphox.write(siphox.plan(self.results, self.dir)[0], self.dir)
        changed = [(s, dict(r, value="39", ranges="fair 40-90") if r["value"] == "38" else r)
                   for s, r in self.results]
        conflicts = siphox.plan(changed, self.dir)[2]
        self.assertEqual(len(conflicts), 1)
        self.assertIn("value '38' stored, '39' in export", conflicts[0])
        self.assertIn("ranges", conflicts[0])


class Ranges(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(fh.parse_ranges("optimal 85-95; good 70-105"),
                         [("optimal", 85, 95), ("good", 70, 105)])
        self.assertEqual(fh.parse_ranges("reference <5.7"), [("reference", None, 5.7)])
        self.assertEqual(fh.parse_ranges("reference >40"), [("reference", 40, None)])
        self.assertEqual(fh.parse_ranges(""), [])
        with self.assertRaises(ValueError):
            fh.parse_ranges("normal: 3 to 5")

    def test_classify(self):
        r = fh.parse_ranges("optimal 80-100; good 60-100; fair 40-100")
        self.assertEqual(fh.classify("90", r), ("best", "optimal"))
        self.assertEqual(fh.classify("60", r), ("inner", "good"))   # bounds are inclusive
        self.assertEqual(fh.classify("34", r), ("out", "low"))
        self.assertEqual(fh.classify("101", r), ("out", "high"))
        self.assertEqual(fh.classify("<0.5", r), ("unknown", "not compared"))
        self.assertEqual(fh.classify("5", []), ("unknown", "no range given"))


if __name__ == "__main__":
    unittest.main()


class Duplicates(unittest.TestCase):
    def test_same_date_and_lab_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "albumin.csv"), "w") as f:
                f.write("date,value,unit,ranges,lab,test,notes\n"
                        "2025-06-08,5.11,g/dL,,SiPhox,Albumin,panel A\n"
                        "2025-06-08,5.28,g/dL,,SiPhox,Albumin,panel B\n"
                        "2025-06-08,x,g/dL,optimal nonsense,SiPhox,Albumin,\n")
            old, fh.ROOT = fh.ROOT, d
            try:
                errors = []
                fh.check_labs("albumin.csv", errors)
            finally:
                fh.ROOT = old
            self.assertEqual(len(errors), 1)                 # only the unreadable range
            self.assertIn("ranges", errors[0])
