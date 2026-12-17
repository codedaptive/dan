# codechi:test zit
"""Unit tests for the newest write time in a folder's top two levels."""

import pytest
import unittest

from unittest.mock import patch

from dan.buildq import artifacts
from dan.buildq.artifacts import newest_write


class NewestWriteTests(unittest.TestCase):
    OLD = 1704000000
    NEW = 1704067200

    @pytest.fixture(autouse=True)
    def setup_files(self, tmp_path, shared_files):
        self.fs = shared_files
        self.base = tmp_path
        self.t = self.base / "t"
        self.entry = self.t / "entry"
        self.inner = self.entry / "inner"
        self.deep = self.inner / "deep"
        self.fs.ensure_folder(self.deep)
        self.fs.write((self.deep / "file"), "x")
        self.paths = [self.deep / "file", self.deep, self.inner, self.entry, self.t]

    def stamp(self, newest=None):
        """Every path written at OLD, then newest (if given) at NEW: children first, so a folder's own mtime stays."""
        for p in self.paths:
            self.fs.set_times(p, (self.OLD, self.OLD))
        if newest is not None:
            self.fs.set_times(newest, (self.OLD, self.NEW))

    def test_newest_write(self):
        rows = [("folder", self.t, self.NEW), ("entry", self.entry, self.NEW),
                ("entrys-entry", self.inner, self.NEW), ("too-deep", self.deep / "file", self.OLD)]
        for case, path, expected in rows:
            with self.subTest(case=case):
                self.stamp(path)
                self.assertEqual(newest_write(self.t, self.fs), expected)

    def test_at_most_list_cap_entries_are_read_per_folder(self):
        c = self.base / "c"
        for i in range(5):
            for j in range(5):
                self.fs.ensure_folder((c / f"d{i}" / f"f{j}"))
        seen = set()
        real = self.fs.info

        def lstat(p, *, follow=True):
            if not follow:
                seen.add(p)
            return real(p, follow=follow)

        with patch.object(artifacts, "LIST_CAP", 2), patch.object(self.fs, "info", lstat):
            newest_write(c, self.fs)
        # c, 2 of its 5 entries and 2 of the 5 entries of each of those.
        self.assertEqual(len(seen), 7)

    def test_a_missing_folder_counts_as_written_now(self):
        self.assertEqual(newest_write(self.base / "gone", self.fs), float("inf"))
