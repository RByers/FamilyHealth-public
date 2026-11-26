"""Offline tests for the records-import skill's records.py and fh.py's document index check."""
import csv
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "records-import"))
import records  # noqa: E402
fh = records.fh

INDEX = ["date", "file", "pages", "kind", "source", "summary", "records", "notes"]


def write(path, text, mode="w"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode) as f:
        f.write(text)
    return path


def write_rows(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    return path


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(tmp.name, "repo")
        self.protected = os.path.join(tmp.name, "protected")
        self.person = os.path.join(self.root, "people", "Ann")
        self.docs = os.path.join(self.person, "data", "documents")
        self.labs = os.path.join(self.person, "data", "labs")
        self.inbox = os.path.join(tmp.name, "inbox")
        os.makedirs(self.docs)

    def src(self, name, data=b"report one"):
        return write(os.path.join(self.inbox, name), data, "wb")

    def store(self, src, name):
        return records.store("Ann", src, name, root=self.root, protected=self.protected)


class Store(Case):
    def test_small_file_is_copied_into_the_repo(self):
        self.store(self.src("a.pdf"), "2025-01-02-blood-test.pdf")
        dest = os.path.join(self.docs, "2025-01-02-blood-test.pdf")
        self.assertTrue(os.path.isfile(dest) and not os.path.islink(dest))
        self.assertFalse(os.path.exists(os.path.join(self.docs, "SHA256SUMS")))

    def test_large_file_goes_to_the_protected_drive(self):
        data = b"x" * (records.LARGE + 1)
        self.store(self.src("big.pdf", data), "2025-01-02-chart-copy.pdf")
        dest = os.path.join(self.docs, "2025-01-02-chart-copy.pdf")
        self.assertTrue(os.path.islink(dest))
        self.assertTrue(os.readlink(dest).startswith(self.protected))
        self.assertEqual(os.stat(dest).st_mode & 0o777, 0o444)
        self.assertEqual(os.stat(os.path.dirname(os.readlink(dest))).st_mode & 0o222, 0)
        with open(os.path.join(self.docs, "SHA256SUMS")) as f:
            self.assertEqual(f.read().split(), [records.sha256(dest), "2025-01-02-chart-copy.pdf"])

    def test_large_file_goes_under_the_account_owning_the_persons_repo(self):
        base = os.path.join(os.path.dirname(self.protected), "permanent")
        os.makedirs(os.path.join(base, "ann-health"))
        data = b"x" * (records.LARGE + 1)
        with mock.patch.object(records.drive, "BASE", base), \
                mock.patch.dict(os.environ, {"USER": "someone-else"}):
            records.store("Ann", self.src("big.pdf", data), "2025-01-02-chart-copy.pdf", root=self.root)
        dest = os.path.join(self.docs, "2025-01-02-chart-copy.pdf")
        self.assertTrue(os.readlink(dest).startswith(os.path.join(base, "ann-health", "projects")))

    def test_same_bytes_are_refused_under_any_name(self):
        self.store(self.src("a.pdf"), "2025-01-02-blood-test.pdf")
        with self.assertRaisesRegex(records.Problem, "already stored as 2025-01-02-blood-test.pdf"):
            self.store(self.src("copy.pdf"), "2025-01-03-other.pdf")

    def test_large_duplicate_is_found_when_the_link_dangles(self):
        self.store(self.src("big.pdf", b"x" * (records.LARGE + 1)), "2025-01-02-chart-copy.pdf")
        target = os.readlink(os.path.join(self.docs, "2025-01-02-chart-copy.pdf"))
        os.chmod(os.path.dirname(target), 0o755)
        os.remove(target)                       # as on a machine without the protected drive
        found = records.inspect("Ann", [os.path.join(self.inbox, "big.pdf")], root=self.root)[0]
        self.assertEqual(found["duplicate"], "already stored as 2025-01-02-chart-copy.pdf")

    def test_name_clash_and_bad_name(self):
        self.store(self.src("a.pdf"), "2025-01-02-blood-test.pdf")
        with self.assertRaisesRegex(records.Problem, "already exists"):
            self.store(self.src("b.pdf", b"other"), "2025-01-02-blood-test.pdf")
        with self.assertRaisesRegex(records.Problem, "YYYY-MM-DD"):
            self.store(self.src("c.pdf", b"third"), "Blood Test.pdf")

    def test_dry_run_writes_nothing(self):
        records.store("Ann", self.src("a.pdf"), "2025-01-02-x.pdf", root=self.root, dry_run=True)
        self.assertEqual(os.listdir(self.docs), [])


class Inspect(Case):
    def test_duplicates_within_a_batch_and_storage(self):
        a, b = self.src("a.png"), self.src("b.png")
        big = self.src("big.png", b"x" * (records.LARGE + 1))
        got = records.inspect("Ann", [a, b, big], root=self.root)
        self.assertEqual([d["duplicate"] for d in got], ["", "same file as " + a, ""])
        self.assertEqual([d["keep"] for d in got], ["git", "git", "protected drive"])

    def test_text_layer(self):
        page = "Hemoglobin 140 g/L " * 5
        self.assertEqual(records.text_layer([page, page]), "text")
        self.assertEqual(records.text_layer(["", " \n"]), "scanned")
        self.assertEqual(records.text_layer([page, "", page, "stamp"]), "mixed (scanned pages: 2,4)")


class Index(Case):
    def rows(self, *rows):
        return write_rows(os.path.join(self.inbox, "index.csv"), INDEX, rows)

    def merge(self, path, **kw):
        return records.merge_index("Ann", path, root=self.root, **kw)

    def stored(self):
        with open(os.path.join(self.person, "data", "documents.csv"), newline="") as f:
            return list(csv.DictReader(f))

    def test_rows_are_added_sorted_and_never_twice(self):
        self.store(self.src("a.pdf"), "2025-03-01-chart-copy.pdf")
        write(os.path.join(self.person, "visits", "2025-02-01-clinic.md"), "x")
        late = ("2025-02-01", "2025-03-01-chart-copy.pdf", "4-5", "clinic-note", "Dr. Lee", "Visit, with a comma",
                "visits/2025-02-01-clinic.md", "")
        early = ("2024-12-01", "2025-03-01-chart-copy.pdf", "1-3", "lab", "LabCo", "Ferritin low", "", "")
        lines, ok = self.merge(self.rows(late, early))
        self.assertTrue(ok)
        self.assertEqual([r["pages"] for r in self.stored()], ["1-3", "4-5"])
        self.assertEqual(self.stored()[1]["summary"], "Visit, with a comma")
        lines, ok = self.merge(self.rows(late))
        self.assertEqual((lines, ok), (["already indexed: 2025-03-01-chart-copy.pdf 4-5"], True))
        self.assertEqual(len(self.stored()), 2)

    def test_problems_write_nothing(self):
        self.store(self.src("a.pdf"), "2025-03-01-x.pdf")
        good = ("2025-03-01", "2025-03-01-x.pdf", "", "lab", "LabCo", "Ferritin low", "", "")
        for bad, message in (
            (("2025-03-01", "missing.pdf", "", "lab", "", "s", "", ""), "missing.pdf doesn't exist"),
            (("2025-03-01", "2025-03-01-x.pdf", "2", "letter", "", "s", "", ""), "kind must be one of"),
            (("2025-03-01", "2025-03-01-x.pdf", "p3", "lab", "", "s", "", ""), "pages 'p3'"),
            (("2025-03-01", "2025-03-01-x.pdf", "3", "lab", "", "s", "visits/none.md", ""), "visits/none.md doesn't exist"),
            (("March 2025", "2025-03-01-x.pdf", "3", "lab", "", "s", "", ""), "isn't YYYY-MM-DD"),
        ):
            lines, ok = self.merge(self.rows(good, bad))
            self.assertFalse(ok)
            self.assertIn(message, lines[0])
            self.assertFalse(os.path.exists(os.path.join(self.person, "data", "documents.csv")))

    def test_changed_row_is_a_problem(self):
        self.store(self.src("a.pdf"), "2025-03-01-x.pdf")
        self.merge(self.rows(("2025-03-01", "2025-03-01-x.pdf", "", "lab", "LabCo", "Ferritin low", "", "")))
        lines, ok = self.merge(self.rows(("2025-03-01", "2025-03-01-x.pdf", "", "lab", "LabCo", "Ferritin high", "", "")))
        self.assertFalse(ok)
        self.assertIn("indexed with different content", lines[0])

    def test_check_wants_a_row_for_every_original(self):
        self.store(self.src("a.pdf"), "2025-03-01-x.pdf")
        write(os.path.join(self.docs, "2025-03-01-x.pdf.txt"), "Transcribed by a test\n")   # a transcript
        write(os.path.join(self.docs, "notes.txt"), "an original that happens to be text\n")
        schema = records.index_schema()

        def check():                             # fh reads people/ under its ROOT
            errors, old = [], fh.ROOT
            fh.ROOT = self.root
            try:
                fh.check_documents("Ann", [schema], errors)
            finally:
                fh.ROOT = old
            return errors

        errors = check()
        self.assertEqual(len(errors), 2)
        self.assertIn("2025-03-01-x.pdf: no row", errors[0])
        self.assertIn("notes.txt: no row", errors[1])
        self.merge(self.rows(("2025-03-01", "2025-03-01-x.pdf", "", "lab", "LabCo", "Ferritin low", "", ""),
                             ("2025-03-02", "notes.txt", "", "family-notes", "Ann", "Notes", "", "")))
        self.assertEqual(check(), [])


    def test_check_wants_a_transcript_for_a_protected_file(self):
        big = b"x" * (records.LARGE + 1)
        self.store(self.src("scan.pdf", big), "2025-03-01-chart-copy.pdf")
        self.store(self.src("xray.png", big + b"y"), "2025-03-01-xray.png")
        self.merge(self.rows(("2025-03-01", "2025-03-01-chart-copy.pdf", "", "consult", "Dr. Lee", "Letter", "", ""),
                             ("2025-03-01", "2025-03-01-xray.png", "", "image", "Clinic", "X-ray image", "", "")))
        schema = records.index_schema()

        def check():
            errors, old = [], fh.ROOT
            fh.ROOT = self.root
            try:
                fh.check_documents("Ann", [schema], errors)
            finally:
                fh.ROOT = old
            return errors

        errors = check()
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("needs a transcript, 2025-03-01-chart-copy.pdf.txt", errors[0])
        write(os.path.join(self.docs, "2025-03-01-chart-copy.pdf.txt"), "Transcribed by a test\n")
        self.assertEqual(check(), [])


class Labs(Case):
    def setUp(self):
        super().setUp()
        write_rows(os.path.join(self.labs, "ferritin.csv"), records.siphox.COLUMNS, [
            ("2025-01-10", "80", "ug/L", "reference 30-300", "LabCo", "Ferritin", ""),
            ("2025-03-01", "90.0", "ug/L", "reference 30-300", "LabCo", "Ferritin", ""),
        ])

    def merge(self, *rows, **kw):
        path = write_rows(os.path.join(self.inbox, "labs.csv"), records.LAB_ROW, rows)
        return records.merge_labs("Ann", path, root=self.root, **kw)

    def stored(self, stem="ferritin"):
        return records.siphox.read_rows(os.path.join(self.labs, stem + ".csv"))

    def test_new_results_are_added_in_date_order(self):
        lines, ok = self.merge(
            ("ferritin", "2025-02-01", "85", "ug/L", "reference 30-300", "LabCo", "Ferritin", ""),
            ("tsh", "2025-02-01", "2.1", "mIU/L", "reference 0.3-4", "LabCo", "TSH", ""))
        self.assertTrue(ok)
        self.assertEqual([r["date"] for r in self.stored()], ["2025-01-10", "2025-02-01", "2025-03-01"])
        self.assertEqual(self.stored("tsh")[0]["value"], "2.1")
        self.assertIn("NEW MARKER FILE: tsh.csv", " ".join(lines))
        self.assertNotIn("NEW MARKER FILE: ferritin.csv", " ".join(lines))

    def test_stored_result_is_skipped(self):
        lines, ok = self.merge(("ferritin", "2025-03-01", "90", "ug/L", "reference 30-300", "LabCo", "FERRITIN", ""))
        self.assertEqual((lines, ok), (["already stored: ferritin 2025-03-01 90 ug/L"], True))
        self.assertEqual(len(self.stored()), 2)

    def test_conflict_writes_nothing_at_all(self):
        lines, ok = self.merge(
            ("ferritin", "2025-02-01", "85", "ug/L", "reference 30-300", "LabCo", "Ferritin", ""),
            ("ferritin", "2025-03-01", "9.0", "ug/L", "reference 30-300", "LabCo", "Ferritin", ""))
        self.assertFalse(ok)
        self.assertIn("CONFLICT: LabCo result stored as 90.0 ug/L, document says 9.0 ug/L", lines[0])
        self.assertEqual(len(self.stored()), 2)

    def test_same_value_under_another_lab_needs_a_decision(self):
        row = ("ferritin", "2025-03-01", "90", "ug/L", "reference 30-300", "Lab Co Ltd", "Ferritin", "")
        lines, ok = self.merge(row)
        self.assertFalse(ok)
        self.assertIn("POSSIBLE DUPLICATE", lines[0])
        lines, ok = self.merge(row, separate=True)
        self.assertTrue(ok)
        self.assertEqual(len(self.stored()), 3)

    def test_repeat_within_one_file_is_stored_once(self):
        row = ("ferritin", "2025-02-01", "85", "ug/L", "reference 30-300", "LabCo", "Ferritin", "")
        self.merge(row, row)
        self.assertEqual(len(self.stored()), 3)

    def test_bad_rows(self):
        lines, ok = self.merge(("Ferritin", "Feb 1", "", "ug/L", "30 to 300", "LabCo", "Ferritin", ""))
        self.assertFalse(ok)
        text = "\n".join(lines)
        for message in ("isn't a kebab-case", "isn't YYYY-MM-DD", "value is empty", "can't read range"):
            self.assertIn(message, text)

    def test_questions_point_at_likely_misreadings(self):
        lines, ok = self.merge(
            ("ferritin", "2025-04-01", "850", "ug/L", "reference 30-300", "LabCo", "Ferritin", ""),
            ("ferritin", "2025-05-01", "85", "ug/L", "reference 30-300", "LabCo", "Ferritin", "flagged H by lab"),
            ("ferritin", "2025-06-01", "85", "ng/mL", "reference 30-300", "LabCo", "Ferritin", ""),
            ("ferritin", "2025-07-01", "20", "ug/L", "reference 30-300", "LabCo", "Ferritin", "flagged L by lab"))
        self.assertTrue(ok)
        checks = [line for line in lines if line.startswith("CHECK")]
        self.assertEqual(len(checks), 4, checks)
        self.assertIn("is high for 'reference 30-300' but the notes record no lab flag", checks[0])
        self.assertIn("is far from earlier results (median 85)", checks[1])
        self.assertIn("is inside 'reference 30-300' but the notes say the lab flagged it", checks[2])
        self.assertIn("earlier LabCo results are in ug/L", checks[3])

    def test_dry_run_writes_nothing(self):
        self.merge(("ferritin", "2025-02-01", "85", "ug/L", "reference 30-300", "LabCo", "Ferritin", ""), dry_run=True)
        self.assertEqual(len(self.stored()), 2)


class Verify(Case):
    PAGE = ("Patient: DOE, ANN\n"
            "   Test                 Flag   Result     Reference Range - Units\n"
            "   Ferritin                    85         30 - 300   ug/L\n"
            "   Hemoglobin A1C/Total Hemoglobin\n"
            "                               5.7        <6.0       %\n"
            "   Vitamin B12          L      1250       138 - 652  pmol/L\n" + "filler text " * 10)

    def check(self, *rows):
        path = write_rows(os.path.join(self.inbox, "labs.csv"), records.LAB_ROW, rows)
        old = records.pdf_pages
        records.pdf_pages = lambda pdf: [self.PAGE]
        self.addCleanup(setattr, records, "pdf_pages", old)
        return records.verify("report.pdf", path)

    def test_values_beside_their_names_pass(self):
        self.assertEqual(self.check(
            ("ferritin", "2025-02-01", "85", "ug/L", "reference 30-300", "LabCo", "Ferritin", ""),
            ("hba1c", "2025-02-01", "5.7", "%", "reference <6", "LabCo", "Hemoglobin A1C/Total Hemoglobin", ""),
            ("vitamin-b12", "2025-02-01", "1250", "pmol/L", "reference 138-652", "LabCo", "Vitamin B12", "")), [])

    def test_misread_values_and_names_are_reported(self):
        got = self.check(
            ("ferritin", "2025-02-01", "8.5", "ug/L", "", "LabCo", "Ferritin", ""),
            ("vitamin-b12", "2025-02-01", "125", "pmol/L", "", "LabCo", "Vitamin B12", ""),
            ("hba1c", "2025-02-01", "5", "%", "", "LabCo", "Hemoglobin A1C/Total Hemoglobin", ""),
            ("tsh", "2025-02-01", "2.1", "mIU/L", "", "LabCo", "TSH", ""))
        self.assertEqual(len(got), 4, got)
        self.assertIn("value '8.5' isn't beside 'Ferritin'", got[0])
        self.assertIn("test name 'TSH' isn't in the text", got[3])

    def test_scanned_file_is_refused(self):
        old = records.pdf_pages
        records.pdf_pages = lambda pdf: [""]
        self.addCleanup(setattr, records, "pdf_pages", old)
        with self.assertRaisesRegex(records.Problem, "no complete text layer"):
            records.verify("scan.pdf", os.devnull)


if __name__ == "__main__":
    unittest.main()
