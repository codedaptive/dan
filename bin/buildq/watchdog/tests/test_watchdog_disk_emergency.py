#!/usr/bin/env python3
"""Unit tests for the watchdog's disk emergency (D420; Bob, 2026-11-13, creator #4178: below 20 GB free, delete Time
Machine's local snapshots, the compile cache's generations other than the newest, and sccache's entries beyond its
cap, and log each action). Every path is a temp folder and every command a fake: nothing here touches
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
# asked at all; the lines returned, None when free space is unknown and one line is logged instead; what stays in
# the cache and goes to the trash; the sccache entries left; a token every returned line holds).
ROWS = {
    "at-or-above-20-gb-nothing-is-looked-at": (
        dict(free=20.0, listing=LISTING, folders=["v1.53", "v1.54"]),
        dict(deleted=None, lines=0, left=["v1.53", "v1.54"])),
    "free-space-unknown": (
        dict(free=None, folders=["v1.53", "v1.54"], listing=LISTING),
        dict(deleted=None, lines=None, left=["v1.53", "v1.54"])),
    "snapshots-deleted-oldest-first": (
        dict(listing=LISTING), dict(deleted=[OLD, NEW], lines=2)),
    "snapshots-that-will-not-go-are-logged": (
        dict(listing=LISTING, refuse={OLD, NEW}), dict(deleted=[OLD, NEW], lines=2, line_has="not deleted")),
    "compile-cache-generations-but-the-newest-go-and-nothing-else": (
        dict(folders=["v1.9", "v1.10", "v1.53", "v1.54", "notes"], files=["lock", "v1.validation"]),
        dict(lines=1, left=["lock", "notes", "v1.54", "v1.validation"], trashed=["v1.10", "v1.53", "v1.9"])),
    "one-generation-alone-is-the-newest-and-stays": (dict(folders=["v1.54"]), dict(left=["v1.54"])),
    "sccache-loses-its-oldest-files-down-to-its-cap": (
        dict(cap=250), dict(lines=1, sccache=["entry3", "entry4"])),
    "sccache-within-its-cap-is-left-alone": (dict(cap=500), dict()),
}


class Emergency(unittest.TestCase):
    def test_disk_emergency(self):
        for name, (given, want) in ROWS.items():
            with self.subTest(name), tempfile.TemporaryDirectory(prefix="disk-emergency-") as tmp:
                self.check_row(Path(tmp), {"free": 12.0, "listing": "", "refuse": (), "folders": [], "files": [],
                                           "cap": 10 ** 12, **given},
                               {"deleted": [], "lines": 0, "left": [], "trashed": [], "sccache": SCCACHE,
                                "line_has": "", **want})

    def check_row(self, root, given, want):
        wd, _ = SETUP["load_watchdog"]()
        calls, spawned, out = [], [], io.StringIO()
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
        def run(argv, **kwargs):
            calls.append(argv)
            return tmutil(argv, **kwargs) if argv[0] == "tmutil" else SETUP["done"]()

        def spawn(argv, **kwargs):
            spawned.append(argv)

        with (patch("subprocess.run", side_effect=run), patch("subprocess.Popen", side_effect=spawn),
              contextlib.redirect_stdout(out)):
            lines = wd.disk_emergency(free=lambda: given["free"], run=run, cache=cache, sccache=sccache,
                                      cap=given["cap"], trash=trash, spawn=spawn)
        self.assertFalse([argv for argv in calls + spawned if any("herdr" in str(a) or "codeteam2" in str(a)
                                                                   for a in argv)])
        self.assertTrue(all(line in out.getvalue() for line in lines))
        self.assertEqual(tmutil.calls[1:], [["tmutil", "deletelocalsnapshots", d] for d in want["deleted"] or []])
        if want["deleted"] is None:
            self.assertEqual(tmutil.calls, [])
        if want["lines"] is None:
            self.assertTrue(out.getvalue().strip())
        else:
            self.assertEqual(len(lines), want["lines"], lines)
        self.assertTrue(all(want["line_has"] in line for line in lines), lines)
        self.assertEqual(sorted(p.name for p in cache.iterdir()), want["left"])
        trashed = sorted(p.name.split("-", 2)[2] for p in trash.iterdir()) if trash.exists() else []
        self.assertEqual(trashed, want["trashed"])
        self.assertEqual(spawned, [["sh", "-c", f"rm -rf {trash}/*"]] if want["trashed"] else [])
        self.assertEqual(sorted(p.name for p in sccache.rglob("entry*")), want["sccache"])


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
