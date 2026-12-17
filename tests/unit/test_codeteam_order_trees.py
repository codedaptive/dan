# codechi:test zut
"""Unit tests for work-order tree discovery."""

import json
import pytest
import unittest

from dan.buildq.artifacts import order_trees


class OrderTreesTests(unittest.TestCase):
    @pytest.fixture(autouse=True)
    def setup_files(self, tmp_path, shared_files):
        self.fs = shared_files
        self.base = tmp_path
        self.root = self.base
        self.records = self.root / "land" / "wo"
        self.fs.ensure_folder(self.records)

    def record(self, name, value):
        self.fs.write((self.records / name), json.dumps(value))

    def test_order_trees(self):
        for case in ("recorded-tree", "ignored-records", "malformed-records", "git-markers", "land-clones"):
            with self.subTest(case=case):
                self.root = self.base / case
                self.records = self.root / "land" / "wo"
                self.fs.ensure_folder(self.records)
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
                    self.fs.write((self.records / "broken.json"), "{")
                    for name, value in (("list.json", []), ("null.json", None), ("null-tree.json", {"tree": None})):
                        self.record(name, value)
                    expected = {self.root / "good-tree"}
                elif case == "git-markers":
                    work = self.root / "wo" / "lane"
                    valid_file, valid_dir = work / "file-git", work / "dir-git"
                    for tree in (valid_file, valid_dir, work / "no-git"):
                        self.fs.ensure_folder(tree)
                    self.fs.write((valid_file / ".git"), "gitdir: temp\n")
                    self.fs.ensure_folder((valid_dir / ".git"))
                    self.fs.write((work / "not-directory"), "file")
                    self.fs.ensure_folder((work / "no-git" / "nested" / ".git"))
                    expected = {valid_file, valid_dir}
                else:
                    itest, validate = self.root / "land" / "itest", self.root / "land" / "validate"
                    for tree in (itest, validate):
                        self.fs.ensure_folder((tree / ".git"))
                    self.assertEqual(order_trees(self.root, files=self.fs), set())
                    self.record("clone.json", {"tree": str(itest)})
                    expected = {itest}
                self.assertEqual(order_trees(self.root, files=self.fs), expected)
