#!/usr/bin/env python3
"""Unit tests for the watchdog's disk emergency (D420; Bob, 2026-11-13, creator #4178: below 20 GB free, delete Time
Machine's local snapshots, the compile cache's generations other than the newest, and sccache's entries beyond its
cap, and tell Bob on General each time). Every path is a temp folder and every command a fake: nothing here touches
this machine's snapshots or caches."""

import contextlib
import io
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
GIB = 2 ** 30
OLD, NEW = "2026-11-13-120007", "2026-11-13-130012"
LISTING = f"Snapshot dates for volume group containing disk /:\n{NEW}\n{OLD}\n"
SCCACHE = [f"entry{i}" for i in range(5)]       # 100 bytes each, entry0 the oldest
# Each row: the setup (free GB, tmutil's listing and the dates it refuses to delete, the compile cache's folders and
# files, sccache's cap with its five entries) and what follows (the snapshot dates deleted, None when tmutil is not
# asked at all; the lines returned; what stays in the cache and goes to the trash; the sccache entries left; the
# tokens of the one message to Bob, None when he is told nothing; the notifications).
ROWS = {
    "at-or-above-20-gb-nothing-is-looked-at": (
        dict(free=20.0, listing=LISTING, folders=["v1.53", "v1.54"]),
        dict(deleted=None, lines=0, left=["v1.53", "v1.54"])),
    "snapshots-deleted-oldest-first-bob-told-once": (
        dict(listing=LISTING),
        dict(deleted=[OLD, NEW], lines=2, said=[OLD, NEW, "12 GB free"])),
    "a-snapshot-that-will-not-go-is-logged-and-noticed-not-posted": (
        dict(listing=LISTING, refuse={OLD, NEW}),
        dict(deleted=[OLD, NEW], lines=2, line_has="not deleted: Failed to delete local snapshot", notified=1)),
    "compile-cache-generations-but-the-newest-go-and-nothing-else": (
        dict(folders=["v1.9", "v1.10", "v1.53", "v1.54", "notes"], files=["lock", "v1.validation"]),
        dict(lines=1, left=["lock", "notes", "v1.54", "v1.validation"], trashed=["v1.10", "v1.53", "v1.9"],
             said=["v1.9, v1.10, v1.53"])),
    "one-generation-alone-is-the-newest-and-stays": (dict(folders=["v1.54"]), dict(left=["v1.54"])),
    "sccache-loses-its-oldest-files-down-to-its-cap": (
        dict(cap=250), dict(lines=1, sccache=["entry3", "entry4"], said=["removed sccache's 3 oldest files"])),
    "sccache-within-its-cap-is-left-alone": (dict(cap=500), dict()),
}


class Emergency(unittest.TestCase):
    def test_disk_emergency(self):
        for name, (given, want) in ROWS.items():
            with self.subTest(name), tempfile.TemporaryDirectory(prefix="disk-emergency-") as tmp:
                self.check_row(Path(tmp), {"free": 12.0, "listing": "", "refuse": (), "folders": [], "files": [],
                                           "cap": 10 ** 12, **given},
                               {"deleted": [], "lines": 0, "left": [], "trashed": [], "sccache": SCCACHE,
                                "said": None, "line_has": "", "notified": 0, **want})

    def check_row(self, root, given, want):
        wd, _ = SETUP["load_watchdog"]()
        notified, said, spawned = [], [], []
        cache, sccache, trash = root / "moot-compilation-cache" / "builtin", root / "sccache", root / "trash"
        cache.mkdir(parents=True)
        for folder in given["folders"]:
            (cache / folder).mkdir()
        for file in given["files"]:
            (cache / file).write_text("x")
        for i, entry in enumerate(SCCACHE):
            (sccache / str(i % 2)).mkdir(parents=True, exist_ok=True)
            (sccache / str(i % 2) / entry).write_bytes(b"x" * 100)
            os.utime(sccache / str(i % 2) / entry, (1000 + i, 1000 + i))
        tmutil = SETUP["FakeTmutil"](given["listing"], given["refuse"])
        with (patch.object(SETUP["module"]("disk_emergency"), "notify", lambda title, body: notified.append(body)),
              contextlib.redirect_stdout(io.StringIO())):
            lines = wd.disk_emergency(free=lambda: given["free"], run=tmutil, cache=cache, sccache=sccache,
                                      cap=given["cap"], trash=trash, spawn=lambda argv, **kw: spawned.append(argv),
                                      say=said.append)
        self.assertEqual(tmutil.calls[1:], [["tmutil", "deletelocalsnapshots", d] for d in want["deleted"] or []])
        if want["deleted"] is None:
            self.assertEqual(tmutil.calls, [])
        self.assertEqual(len(lines), want["lines"], lines)
        self.assertTrue(all(want["line_has"] in x for x in lines), lines)
        self.assertEqual(sorted(p.name for p in cache.iterdir()), want["left"])
        trashed = sorted(p.name.split("-", 2)[2] for p in trash.iterdir()) if trash.exists() else []
        self.assertEqual(trashed, want["trashed"])
        self.assertEqual(spawned, [["sh", "-c", f"rm -rf {trash}/*"]] if want["trashed"] else [])
        self.assertEqual(sorted(p.name for p in sccache.rglob("entry*")), want["sccache"])
        self.assertEqual(len(said), 0 if want["said"] is None else 1)
        for token in want["said"] or []:
            self.assertIn(token, said[0])
        self.assertEqual(len(notified), want["notified"])


class Cap(unittest.TestCase):
    def test_size_bytes_reads_sizes_as_sccache_does(self):
        wd, _ = SETUP["load_watchdog"]()
        for text, size in (("80G", 80 * GIB), ("512M", 512 * 2 ** 20), ("1T", 2 ** 40), ("1234", 1234),
                           ("lots", None), (None, None)):
            with self.subTest(text):
                self.assertEqual(wd.size_bytes(text), size)

    def test_sccache_cap(self):
        config = '[cache.disk]\ndir = "/x"\nsize = 214748364800\n'
        rows = {"the-smallest-team-cap-wins-over-the-config-file": (
                    {"a": '[env]\nSCCACHE_CACHE_SIZE = "120G"\n', "b": '[env]\nSCCACHE_CACHE_SIZE = "80G"\n',
                     "c": 'product = "c"\n'}, config, 80 * GIB),
                "with-no-team-setting-the-config-file-says": ({"c": 'product = "c"\n'}, config, 200 * GIB),
                "with-neither-there-is-no-cap": ({}, None, None)}
        wd, _ = SETUP["load_watchdog"]()
        for name, (teams, conf, cap) in rows.items():
            with self.subTest(name), tempfile.TemporaryDirectory(prefix="sccache-cap-") as tmp:
                root = Path(tmp)
                (root / "teams").mkdir()
                for team, text in teams.items():
                    (root / "teams" / f"{team}.toml").write_text(text)
                if conf:
                    (root / "config").write_text(conf)
                self.assertEqual(wd.sccache_cap(teams=root / "teams", devlop=root, config=root / "config"), cap)


if __name__ == "__main__":
    unittest.main()
