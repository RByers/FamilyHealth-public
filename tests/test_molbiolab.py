"""Offline tests for the MolBioLab infection importer."""
import contextlib
import csv
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAB = os.path.join(ROOT, "tests", "fixtures", "molbiolab")
sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "molbiolab-import"))
import molbiolab  # noqa: E402


class Build(unittest.TestCase):
    def setUp(self):
        self.rows, self.pooled = molbiolab.build(LAB, "Testperson")
        self.by = {r["sample"]: r for r in self.rows}

    def test_selection_and_order(self):
        self.assertEqual([r["sample"] for r in self.rows], ["S1", "S9", "S10", "S11"])
        self.assertEqual(self.pooled, ["S2"])                 # pooled family swab skipped

    def test_primary_row(self):
        r = self.by["S10"]
        self.assertEqual(r["date"], "2025-05-06")
        self.assertEqual(r["symptoms"], "Sore throat, cough")  # newline collapsed
        self.assertEqual((r["organism"], r["type"]), ("Rhinovirus A", "HRV-A99"))
        self.assertEqual(r["positive"], "ENT rc (20, 87.0°)")
        self.assertEqual(r["negative"], "RVPv1")
        self.assertEqual(r["sequencing"],
                         "run Q1-NB01, Q2-NB02; closest Y1.1 99.5% identity (May 2025, Nowhere)")
        self.assertEqual(r["notes"], "Kept cold; Typing: Synthetic typing note")

    def test_episode_identification_spreads(self):
        r = self.by["S11"]
        self.assertEqual((r["episode"], r["organism"], r["type"]), ("S10", "Rhinovirus A", "HRV-A99"))
        self.assertEqual(r["sequencing"], "")                # only on the sequenced sample
        self.assertEqual(self.by["S1"]["organism"], "")

    def test_two_digit_year_and_time(self):
        rows, _ = molbiolab.build(LAB, "Other")
        self.assertEqual([r["sample"] for r in rows], ["S12"])
        self.assertEqual(molbiolab.iso_date("3/4/24 10:00 AM"), ("2024-03-04", "10:00 AM"))


class Write(unittest.TestCase):
    def run_main(self, root, *args):
        out = io.StringIO()
        with mock.patch.object(molbiolab, "ROOT", root), \
                mock.patch.object(sys, "argv", ["molbiolab.py", "Testperson", "--molbiolab", LAB, *args]), \
                contextlib.redirect_stdout(out):
            code = molbiolab.main()
        return code, out.getvalue()

    def test_write_then_refresh(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "people", "Testperson"))
            path = os.path.join(root, "people", "Testperson", "data", "infections.csv")
            code, out = self.run_main(root)
            self.assertEqual(code, 0)
            self.assertIn("NEW S10", out)
            self.assertFalse(os.path.exists(path))           # report only by default
            self.assertEqual(self.run_main(root, "--write")[0], 0)
            with open(path, newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 4)
            self.assertNotIn("NEW", self.run_main(root)[1])  # idempotent

            # A revised result, and a stored sample MolBioLab no longer has.
            rows[0]["type"] = "old"
            rows.append(dict(rows[0], sample="S99", date="2026-01-01"))
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=molbiolab.COLUMNS, lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
            code, out = self.run_main(root, "--write")
            self.assertEqual(code, 1)
            self.assertIn("CHANGED S1 type: 'old' -> ''", out)
            self.assertIn("GONE S99", out)
            with open(path, newline="") as f:
                samples = [r["sample"] for r in csv.DictReader(f)]
            self.assertEqual(samples, ["S1", "S9", "S10", "S11", "S99"])  # GONE row kept


if __name__ == "__main__":
    unittest.main()
