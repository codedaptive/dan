"""Tests for codeteam2.deck.collect's disk scan: parse_du over a fixture tree, DiskScanner.scan_pass with du
patched, and collect()'s disk entries. Every path is a tempdir fixture and du is text."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import NOW, ReadOnlyHerdr, write_manifest  # noqa: E402
from codeteam2.deck.collect.parse_du import parse_du  # noqa: E402


def du_output(root, sizes_gb):
    """`du -k -d 6` lines for {path under root, '' for the root itself: size in GB}."""
    lines = []
    for rel, gb in sizes_gb.items():
        path = f"{root}/{rel}" if rel else str(root)
        lines.append(f"{int(gb * 2 ** 20)}\t{path}")
    return "\n".join(lines) + "\n"


def disk_tree(root):
    """A team folder: wt-a holds a .git file, wt-a2 (a name that starts like wt-a) and wt-b to wt-f hold a .git
    folder, a worktree is nested inside wt-a, and a plain folder holds a .build. Returns the sizes (GB) a du of it
    would print."""
    root.mkdir()
    (root / "wt-a").mkdir()
    (root / "wt-a" / ".git").write_text("gitdir: /main/.git/worktrees/wt-a\n")
    (root / "wt-a" / "nested" / ".git").mkdir(parents=True)
    for name in ("wt-a2", "wt-b", "wt-c", "wt-d", "wt-e", "wt-f"):
        (root / name / ".git").mkdir(parents=True)
    (root / "plain" / ".build").mkdir(parents=True)
    return {"": 40.0, "wt-a": 6.0, "wt-a/cargo-target": 4.0, "wt-a/src": 1.0, "wt-a/nested": 3.5,
            "wt-a2": 5.5, "wt-b": 5.0, "wt-b/cargo-target": 0.75, "wt-b/target": 2.0, "wt-b/.build": 1.0,
            "wt-b/node_modules": 1.0, "wt-b/.codegraph": 0.5, "wt-b/scratchpad": 0.25,
            "wt-c": 4.0, "wt-d": 3.0, "wt-e": 2.0, "wt-f": 1.0, "plain": 9.0, "plain/.build": 9.0}


class DiskScanTests(unittest.TestCase):
    """parse_du over a fixture tree, DiskScanner.scan_pass with du patched, and collect()'s disk entries."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def _team(self, v2):
        """A team's folder (the scanned root) and its home, with the home's v2 folder only when v2 is set."""
        root = self.root / "team-x"
        home = root / "team"
        home.mkdir(parents=True)
        if v2:
            (home / "v2").mkdir()
        return root, home

    def _scanner(self, root, home):
        return self.c.DiskScanner({"tessa": root}, interval_s=600, cache_dir_for=lambda name: home / "v2" / "deck")

    def _du(self, text):
        return patch("codeteam2.deck.collect.disk_scanner.subprocess.run",
                     return_value=subprocess.CompletedProcess(["du"], 0, stdout=text, stderr=""))

    def test_parse_du(self):
        root = self.root / "team"
        got = parse_du(du_output(root, disk_tree(root)), root)
        parts = {w["path"]: w["parts"] for w in got["worktrees"]}
        rows = [
            # A worktree is a folder with a .git file or folder, and the walk does not go inside one.
            ("the five largest worktrees, largest first", [w["path"] for w in got["worktrees"]],
             [f"{root}/wt-a", f"{root}/wt-a2", f"{root}/wt-b", f"{root}/wt-c", f"{root}/wt-d"]),
            ("their sizes", [w["size_gb"] for w in got["worktrees"]], [6.0, 5.5, 5.0, 4.0, 3.0]),
            ("the team's size", got["size_gb"], 40.0),
            ("part sizes are kept for the build and cache folders only", parts[f"{root}/wt-b"],
             {"cargo-target": 0.75, "target": 2.0, ".build": 1.0, "node_modules": 1.0, ".codegraph": 0.5,
              "scratchpad": 0.25}),
            ("a worktree's other folders are not parts", parts[f"{root}/wt-a"], {"cargo-target": 4.0}),
        ]
        for name, value, want in rows:
            with self.subTest(name):
                self.assertEqual(value, want)

    def test_a_scan_pass_writes_the_team_disk_json_when_its_v2_folder_exists(self):
        root, home = self._team(v2=True)
        with self._du(du_output(root, {"": 2.0, "wt-a": 1.0})) as du:
            self._scanner(root, home).scan_pass()
        disk = json.loads((home / "v2" / "deck" / "disk.json").read_text())
        self.assertEqual(disk["size_gb"], 2.0)
        self.assertEqual(du.call_args.args[0], ["nice", "-n", "19", "du", "-k", "-d", "6", str(root)])

    def test_a_scan_pass_creates_nothing_when_the_team_has_no_v2_folder(self):
        root, home = self._team(v2=False)
        with self._du(du_output(root, {"": 2.0})):
            self._scanner(root, home).scan_pass()
        self.assertEqual(os.listdir(home), [])

    def test_a_scan_pass_skips_a_fresh_disk_json_until_a_scan_is_forced(self):
        root, home = self._team(v2=True)
        deck = home / "v2" / "deck"
        deck.mkdir()
        (deck / "disk.json").write_text(json.dumps({"at": time.time() - 30, "size_gb": 1.0, "worktrees": []}))
        scanner = self._scanner(root, home)
        with self._du(du_output(root, {"": 3.0})) as du:
            scanner.scan_pass()
            skipped = du.call_count
            scanner._force = True
            scanner.scan_pass()
        self.assertEqual(skipped, 0)
        self.assertEqual(json.loads((deck / "disk.json").read_text())["size_gb"], 3.0)
        self.assertEqual(du.call_count, 1)

    def test_collect_gives_a_v1_team_its_scanner_entry_and_the_scanner_entry_beats_disk_json(self):
        root = self.root
        teams = root / "teams"
        teams.mkdir()
        write_manifest(teams / "tessa.toml", "tessa", root / "team-tessa", root / "repo-tessa")
        write_manifest(teams / "bramble.toml", "bramble", root / "team-bramble", root / "repo-bramble")
        tessa_home = root / "team-tessa" / "team"
        (tessa_home / "v2" / "launch").mkdir(parents=True)
        (tessa_home / "v2" / "deck").mkdir()
        (tessa_home / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {}}))
        (tessa_home / "v2" / "deck" / "disk.json").write_text(
            json.dumps({"at": NOW - 100, "size_gb": 1.0, "worktrees": []}))
        bramble_home = root / "team-bramble" / "team"
        bramble_home.mkdir(parents=True)
        (bramble_home / "team.json").write_text(json.dumps({"product": "bramble", "lanes": {}}))
        scanned = {"at": NOW, "teams": {"tessa": {"at": NOW, "size_gb": 9.0, "worktrees": []},
                                        "bramble": {"at": NOW, "size_gb": 4.0, "worktrees": []}}}
        folders = dict(teams_dir=teams, now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="",
                       queue_dir=root / "run" / "queue",
                       metrics_dir=root / "metrics", projects_dir=root / "projects", state_dir=root / "empty-state")
        with_scan = {t["name"]: t for t in self.c.collect(**folders, disk=scanned)["teams"]}
        alone = {t["name"]: t for t in self.c.collect(**folders)["teams"]}
        self.assertEqual(with_scan["bramble"]["state"], "v1")
        self.assertEqual(with_scan["bramble"]["disk"]["size_gb"], 4.0)
        self.assertEqual(with_scan["tessa"]["disk"]["size_gb"], 9.0)
        self.assertEqual(alone["tessa"]["disk"]["size_gb"], 1.0)
        self.assertIsNone(alone["bramble"]["disk"])



if __name__ == "__main__":
    unittest.main()
