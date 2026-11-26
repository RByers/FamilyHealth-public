"""Offline tests for tools/protected.py: where and how raw files are kept on the protected drive."""
import os
import stat
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import protected  # noqa: E402


class Where(unittest.TestCase):
    def test_files_go_under_the_owning_account_whoever_adds_them(self):
        with tempfile.TemporaryDirectory() as base:
            os.mkdir(os.path.join(base, "sam-health"))
            self.assertEqual(protected.root("Sam", base),
                             os.path.join(base, "sam-health", "projects", "FamilyHealth"))

    def test_missing_account_is_an_error(self):
        with tempfile.TemporaryDirectory() as base:
            with self.assertRaisesRegex(ValueError, "ann-health is missing"):
                protected.root("Ann", base)


class Keep(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(lambda: [os.chmod(d, 0o700) for d, _, _ in os.walk(tmp.name)])
        self.dir = os.path.join(tmp.name, "drive", "docs")
        self.src = os.path.join(tmp.name, "src.bin")
        with open(self.src, "wb") as f:
            f.write(b"raw")

    def mode(self, path):
        return stat.S_IMODE(os.stat(path).st_mode)

    def test_own_directory_is_locked_after_adding(self):
        target = protected.keep(self.src, self.dir, "a.bin")
        self.assertEqual(self.mode(target), 0o444)
        self.assertEqual(self.mode(self.dir) & 0o222, 0)
        protected.keep(self.src, self.dir, "b.bin")          # unlocks it again to add more
        self.assertEqual(sorted(os.listdir(self.dir)), ["a.bin", "b.bin"])

    def test_own_shared_directory_keeps_group_write(self):
        os.makedirs(self.dir)
        os.chmod(self.dir, 0o2770)
        protected.keep(self.src, self.dir, "a.bin")
        self.assertEqual(self.mode(self.dir), 0o2570)

    def test_another_accounts_directory_is_written_through_the_group_and_left_alone(self):
        os.makedirs(self.dir)
        os.chmod(self.dir, 0o2770)                           # stands in for a group-writable dir
        target = protected.keep(self.src, self.dir, "a.bin", uid=os.getuid() + 1)
        self.assertEqual(self.mode(target), 0o444)
        self.assertEqual(self.mode(self.dir), 0o2770)

    def test_another_accounts_read_only_directory_is_refused(self):
        os.makedirs(self.dir)
        os.chmod(self.dir, 0o555)
        with self.assertRaisesRegex(ValueError, "belongs to another account"):
            protected.keep(self.src, self.dir, "a.bin", uid=os.getuid() + 1)
        self.assertEqual(self.mode(self.dir), 0o555)

    def test_never_overwrites(self):
        protected.keep(self.src, self.dir, "a.bin")
        with self.assertRaisesRegex(ValueError, "already exists"):
            protected.keep(self.src, self.dir, "a.bin")
        self.assertEqual(self.mode(self.dir) & 0o222, 0)


if __name__ == "__main__":
    unittest.main()
