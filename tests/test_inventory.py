import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from inventory import digest, inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name) / "input"
        self.root.mkdir()
        self.out = self.root.parent / "reports"

    def add(self, name, data=b"demo"):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
        return path

    def read(self, name):
        with (self.out / name).open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_empty(self):
        self.assertEqual(inventory(self.root, self.out)["files"], 0)
        self.assertEqual(self.read("mph_models.csv"), [])

    def test_matching_content_and_names(self):
        self.add("a/X.mph")
        self.add("b/x.MPH", b"else")
        self.add("copy.mph")
        self.add("different.mph", b"longer")
        s = inventory(self.root, self.out, True)
        self.assertEqual((s["duplicate_groups"], s["hashed_files"]), (1, 3))
        for report, expected in [
            ("matching_hashes.csv", {"a/X.mph", "copy.mph"}),
            ("same_name_candidates.csv", {"a/X.mph", "b/x.MPH"}),
        ]:
            self.assertEqual({r["path"] for r in self.read(report)}, expected)

    def test_pairs(self):
        for name in "abc":
            self.add(name + "/blank/test.mph")
        self.add("a/test_finished.mph")
        self.add("b/test_finished.mph", b"")
        self.add("c/test.mph.bak")
        s = inventory(self.root, self.out)
        self.assertEqual(s["outputs"], dict(present=1, empty=1, not_observed=1))
        self.assertEqual(s["models"], 5)
        self.assertEqual(s["empty_models"], 1)

    def test_default_does_not_hash(self):
        self.add("a.mph")
        self.add("b.mph")
        with patch("inventory.digest") as check:
            self.assertIsNone(inventory(self.root, self.out)["duplicate_groups"])
            check.assert_not_called()

    def test_quiet_source_and_relative_paths(self):
        path = self.add("case,1.mph")
        before = path.stat().st_mtime_ns
        inventory(self.root, self.out)
        self.assertEqual(self.read("mph_models.csv")[0]["path"], "case,1.mph")
        self.assertEqual(list(self.root.iterdir()), [path])
        self.assertEqual(path.read_bytes(), b"demo")
        self.assertEqual(path.stat().st_mtime_ns, before)

    def test_nested_output(self):
        with self.assertRaises(ValueError):
            inventory(self.root, self.root / "report")

    def test_existing_output(self):
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            inventory(self.root, self.out)

    def test_changed_file(self):
        path = self.add("test.mph")
        old = path.stat()
        path.write_bytes(b"changed")
        with self.assertRaises(OSError):
            digest(path, old)

    def test_hash_failure(self):
        self.add("a.mph")
        self.add("b.mph")
        with patch("inventory.digest", side_effect=PermissionError("private")):
            s = inventory(self.root, self.out, True)
        self.assertEqual(s["issues"], 2)
        self.assertEqual(s["duplicate_groups"], 0)
        self.assertNotIn("private", str(self.read("issues.csv")))

    def test_shallow_and_csv(self):
        self.add("=1.mph")
        self.add("sub/file.mph")
        inventory(self.root, self.out, recursive=False)
        self.assertEqual([r["path"] for r in self.read("all_files.csv")], ["'=1.mph"])

    def test_skip_link(self):
        target = self.add("a.mph")
        try:
            (self.root / "alias.mph").symlink_to(target)
        except OSError:
            self.skipTest("Link creation unavailable")
        s = inventory(self.root, self.out)
        self.assertEqual((s["models"], s["issues"]), (1, 1))
