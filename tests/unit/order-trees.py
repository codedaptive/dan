#!/usr/bin/env python3
"""Unit tests for work-order tree discovery."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_order_trees import order_trees


class OrderTreesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.records = self.root / "land" / "wo"
        self.records.mkdir(parents=True)

    def record(self, name, value):
        (self.records / name).write_text(json.dumps(value))

    def test_order_trees(self):
        for case in ("recorded-tree", "ignored-records", "malformed-records", "git-markers", "land-clones"):
            with self.subTest(case=case):
                self.root = Path(self.temp.name) / case
                self.records = self.root / "land" / "wo"
                self.records.mkdir(parents=True)
                if case == "recorded-tree":
                    tree = self.root / "elsewhere" / "tree"
                    self.record("active.json", {"tree": str(tree)})
                    expected = {tree}
                elif case == "ignored-records":
                    for name in ("done.landed.json", "old.retired.json"):
                        self.record(name, {"tree": str(self.root / name)})
                    self.record("missing.json", {"other": "value"})
                    expected = set()
                elif case == "malformed-records":
                    self.record("good.json", {"tree": str(self.root / "good-tree")})
                    (self.records / "broken.json").write_text("{")
                    for name, value in (("list.json", []), ("null.json", None), ("null-tree.json", {"tree": None})):
                        self.record(name, value)
                    expected = {self.root / "good-tree"}
                elif case == "git-markers":
                    work = self.root / "wo" / "lane"
                    valid_file, valid_dir = work / "file-git", work / "dir-git"
                    for tree in (valid_file, valid_dir, work / "no-git"):
                        tree.mkdir(parents=True)
                    (valid_file / ".git").write_text("gitdir: temp\n")
                    (valid_dir / ".git").mkdir()
                    (work / "not-directory").write_text("file")
                    (work / "no-git" / "nested" / ".git").mkdir(parents=True)
                    expected = {valid_file, valid_dir}
                else:
                    itest, validate = self.root / "land" / "itest", self.root / "land" / "validate"
                    for tree in (itest, validate):
                        (tree / ".git").mkdir(parents=True)
                    self.assertEqual(order_trees(self.root), set())
                    self.record("clone.json", {"tree": str(itest)})
                    expected = {itest}
                self.assertEqual(order_trees(self.root), expected)


if __name__ == "__main__":
    unittest.main()
