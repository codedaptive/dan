#!/opt/homebrew/bin/python3 -u
"""G1's walls readings, with the walls a fake standing in for dan.paths.walls. check_work_order lets a
zone's work order carry a lock file the zone guard lets every lane edit, and still refuses one the manifest's
orchestrator_owns names (R-3; Orc-Moot #4568, D540: a Rust work order that adds a dependency edge must commit the root
Cargo.lock its build regenerates, D431, and landing refused it as outside the zone). It also reads the walls as the zone
guard does (SPEC v5.5 §18 step 3, "Three readings of the walls"): orchestrator_owns first, whole-repo lanes by area,
reference docs, and a code package folder refused to orc. g1_outside_walls lets a receipt removal cross only when the
request's commit holds the receipt, and an accepted receipt's earlier tests list crosses. Git is never run:
the git ls-tree response is patched."""
import contextlib
import importlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_wall_lockfiles")


class FakeWalls:
    """Answers the wall questions from the paths given, with no lane-shared paths."""

    def __init__(self, locks=(), docs=(), walled=False, area=(), orchestrator=(), zone="mootx01", zone_docs=(),
                 claims=None, lanes=None):
        self.locks, self.docs = set(locks), set(docs)
        self.is_walled, self.area = walled, set(area)
        self.orchestrator, self.zone, self.zone_docs = set(orchestrator), zone, list(zone_docs)
        self.claims, self.lanes, self.lane = claims or {}, lanes or {}, "mootx01"

    def _doc_claim(self, f):
        return self.claims.get(f)

    def orchestrator_owned(self, f):
        return f in self.orchestrator

    def walled(self):
        return self.is_walled

    def in_area(self, f):
        return f in self.area

    def owns_doc(self, f):
        return f in self.docs

    def lockfile(self, f):
        return f in self.locks

    def lane_shared_path(self, f):
        return False


def check(files, walls, zone_path):
    """Return the files accepted by check_work_order, or its refusal and listed paths."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "crates/x").mkdir(parents=True)
        (root / "crates/x/Cargo.toml").write_text("")
        manifest = root / "sample.toml"
        manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                            f'[[lanes]]\nname = "mootx01"\npath = "{zone_path}"\n'
                            '[[lanes]]\nname = "crates"\npath = "crates/x"\n')
        team = cl.Team(manifest)
        rec = {"wo": "w", "zone": walls.zone if walls else "mootx01", "tree": tmp}
        err = io.StringIO()
        with patch.object(cl, "out", return_value=""), patch.object(cl, "work_order_files", return_value=files), \
                patch.object(cl, "zone_docs", return_value=walls.zone_docs if walls else []), \
                patch.object(cl, "guard_walls", return_value=walls), contextlib.redirect_stderr(err):
            try:
                return cl.check_work_order(team, rec)
            except SystemExit as stop:
                listed = [line.strip() for line in err.getvalue().splitlines() if line.startswith("  ")]
                if rec["zone"] == "orc":
                    listed = [(line.split()[0], "crates" in re.findall(r"[\w-]+", line.partition(" ")[2]))
                              for line in listed]
                return ("refused", stop.code, listed)


@pytest.mark.parametrize("files,walls,zone_path,expected", [
    pytest.param(["apps/mootx01/Cargo.toml", "Cargo.lock"], FakeWalls(locks={"Cargo.lock"}), "apps/mootx01",
                 ["apps/mootx01/Cargo.toml", "Cargo.lock"], id="allowed"),
    pytest.param(["apps/mootx01/x.rs", "Package.resolved"], FakeWalls(), "apps/mootx01",
                 ("refused", cl.REFUSED, ["Package.resolved"]), id="owned-by-orchestrator"),
    pytest.param(["apps/mootx01/x.rs", "Cargo.lock", "Cargo.toml"], FakeWalls(locks={"Cargo.lock"}), "apps/mootx01",
                 ("refused", cl.REFUSED, ["Cargo.toml"]), id="other-outside"),
    pytest.param(["apps/mootx01/x.rs", "Cargo.lock"], None, "apps/mootx01",
                 ("refused", cl.REFUSED, ["Cargo.lock"]), id="unreadable-walls"),
    pytest.param(["other/x.py"], FakeWalls(walled=True), ".",
                 ("refused", cl.REFUSED, ["other/x.py"]), id="whole-repo-other-lane"),
    pytest.param(["own/x.py"], FakeWalls(walled=True, area={"own/x.py"}), ".", ["own/x.py"],
                 id="whole-repo-own-area"),
    pytest.param(["docs/reference/OTHER_SPEC.md"],
                 FakeWalls(walled=True, area={"docs/reference/OTHER_SPEC.md"},
                           claims={"docs/reference/OTHER_SPEC.md": ("lane", "other")}), ".",
                 ("refused", cl.REFUSED, ["docs/reference/OTHER_SPEC.md"]), id="whole-repo-other-reference-doc"),
    pytest.param(["apps/mootx01/x"], FakeWalls(orchestrator={"apps/mootx01/x"}), "apps/mootx01",
                 ("refused", cl.REFUSED, ["apps/mootx01/x"]), id="orchestrator-owned-inside-zone"),
    pytest.param(["notes/MOOTX01_SPEC.md"], FakeWalls(zone_docs=["notes/MOOTX01_SPEC.md"]), "apps/mootx01",
                 ("refused", cl.REFUSED, ["notes/MOOTX01_SPEC.md"]), id="non-reference-zone-doc"),
    pytest.param(["docs/reference/MOOTX01_SPEC.md"], FakeWalls(docs={"docs/reference/MOOTX01_SPEC.md"}),
                 "apps/mootx01", ["docs/reference/MOOTX01_SPEC.md"], id="reference-zone-doc"),
    pytest.param(["crates/x/src/lib.rs"], FakeWalls(zone="orc"), "apps/mootx01",
                 ("refused", cl.REFUSED, [("crates/x/src/lib.rs", True)]), id="orc-code-package"),
    pytest.param(["README.md"], FakeWalls(zone="orc"), "apps/mootx01", ["README.md"], id="orc-root-file"),
])
def test_check_work_order_lockfiles(files, walls, zone_path, expected):
    assert check(files, walls, zone_path) == expected


@pytest.mark.parametrize("zone,zone_path,files,committed,root_files,expected", [
    pytest.param("mootx01", "src", ["validation/jin/check/fedcba9876543210.json"], False, ["jin.toml"],
                 ["validation/jin/check/fedcba9876543210.json"], id="replacement-uncommitted"),
    pytest.param("mootx01", "src", ["validation/jin/check/fedcba9876543210.json"], True, ["jin.toml"], [],
                 id="replacement-committed"),
    pytest.param("orc", "src", [".jin/x.json", "validation/jin/check/notes.txt",
                                 "validation/jin/check/0123456789abcdef.json"], False, ["jin.toml"],
                 [".jin/x.json", "validation/jin/check/notes.txt"], id="orc-receipts"),
    pytest.param("mootx01", ".", [".jin/x.json", "validation/jin/check/notes.txt",
                                   "validation/jin/check/0123456789abcdef.json"], False, ["jin.toml"],
                 [".jin/x.json", "validation/jin/check/notes.txt"], id="whole-repo-receipts"),
    pytest.param("mootx01", "src", ["validation/jin/check/0123456789abcdef.json"], False, [],
                 ["validation/jin/check/0123456789abcdef.json"], id="non-ccjin-team"),
    pytest.param("mootx01", "src", ["validation/jin/check/tests-aaaaaaaaaaaaaaaa.txt"], False, ["jin.toml"], [],
                 id="accepted-receipt-earlier-list"),
])
def test_g1_outside_walls_receipt_removal(tmp_path, zone, zone_path, files, committed, root_files, expected):
    receipt = "validation/jin/check/0123456789abcdef.json"
    (tmp_path / receipt).parent.mkdir(parents=True)
    (tmp_path / receipt).write_text("{}")
    if files == ["validation/jin/check/tests-aaaaaaaaaaaaaaaa.txt"]:
        (tmp_path / receipt).write_text(json.dumps({"tests": {"list": "bbbbbbbbbbbbbbbb", "earlier_list": "aaaaaaaaaaaaaaaa"}}))
        (tmp_path / files[0]).write_text("test_one\n")
    manifest = tmp_path / "team.toml"
    manifest.write_text("")
    team = SimpleNamespace(zones={zone: [zone_path]}, manifest=manifest,
                           c=lambda key, default: root_files if key == "root_files" else default)
    status = SimpleNamespace(stdout=json.dumps({"checks": [{"id": "check", "receipt": "0123456789abcdef"}]}))
    with patch.object(cl, "guard_walls", return_value=FakeWalls()), \
            patch.object(cl, "find_tool", return_value=("ccjin", None)), \
            patch.object(cl.subprocess, "run", return_value=status) as run, \
            patch.object(cl, "git", return_value=SimpleNamespace(
                stdout=f"100644 blob {'a' * 40}\t{receipt}\n" if committed else "")) as git:
        assert cl.g1_outside_walls(team, {"zone": zone, "tree": str(tmp_path)}, files) == expected
        if root_files:
            run.assert_called_once_with(["ccjin", "status", "--json"], cwd=str(tmp_path),
                                        capture_output=True, text=True)
        else:
            run.assert_not_called()
        if files == ["validation/jin/check/fedcba9876543210.json"]:
            git.assert_called_once_with(str(tmp_path), "ls-tree", "HEAD", "validation/jin/check/", check=False)
        else:
            git.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main(["-q", __file__]))
