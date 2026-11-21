#!/opt/homebrew/bin/python3 -u
"""check_work_order lets a zone's work order carry a lock file the zone guard lets every lane edit, and still refuses
one the manifest's orchestrator_owns names (R-3; Orc-Moot #4568, D540: a Rust work order that adds a dependency edge
must commit the root Cargo.lock its build regenerates, D431, and landing refused it as outside the zone). Unit: the
walls are a fake standing in for share/claude-hooks/lane_walls.py, and git is never run."""
import contextlib
import importlib.machinery
import importlib.util
import io
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_wall_lockfiles", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class FakeWalls:
    """Answers owns_doc and lockfile, as lane_walls.Walls does, from the paths it is given."""

    def __init__(self, locks=(), docs=()):
        self.locks, self.docs = set(locks), set(docs)

    def owns_doc(self, f):
        return f in self.docs

    def lockfile(self, f):
        return f in self.locks


def check(files, walls):
    """check_work_order for zone mootx01 (apps/mootx01) on a clean tree that changes `files`: the files it returns,
    or ("refused", exit code, the files its message lists)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = root / "sample.toml"
        manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                            '[[lanes]]\nname = "mootx01"\npath = "apps/mootx01"\n')
        team = cl.Team(manifest)
        rec = {"wo": "w", "zone": "mootx01", "tree": tmp}
        err = io.StringIO()
        with patch.object(cl, "out", return_value=""), patch.object(cl, "work_order_files", return_value=files), \
                patch.object(cl, "zone_docs", return_value=[]), patch.object(cl, "guard_walls", return_value=walls), \
                contextlib.redirect_stderr(err):
            try:
                return cl.check_work_order(team, rec)
            except SystemExit as stop:
                listed = [line.strip() for line in err.getvalue().splitlines() if line.startswith("  ")]
                return ("refused", stop.code, listed)


def test_check_work_order_lockfiles():
    allowed = ["apps/mootx01/Cargo.toml", "Cargo.lock"]
    cases = [
        ("allowed", allowed, FakeWalls(locks={"Cargo.lock"}), allowed),
        ("owned_by_orchestrator", ["apps/mootx01/x.rs", "Package.resolved"], FakeWalls(),
         ("refused", cl.REFUSED, ["Package.resolved"])),
        ("other_outside", ["apps/mootx01/x.rs", "Cargo.lock", "Cargo.toml"], FakeWalls(locks={"Cargo.lock"}),
         ("refused", cl.REFUSED, ["Cargo.toml"])),
        ("unreadable_walls", ["apps/mootx01/x.rs", "Cargo.lock"], None, ("refused", cl.REFUSED, ["Cargo.lock"])),
    ]
    failed = []
    for name, files, walls, expected in cases:
        try:
            assert check(files, walls) == expected
        except (Exception, SystemExit) as exc:
            failed.append(name)
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {name}")
    assert not failed, f"failed rows: {', '.join(failed)}"


# Run as a script (zone-tool and Stage 2 run tests/unit's plain scripts with python3); pytest, given the file by path,
# imports it without running this and collects the test_ functions (Orc-Codeteam-jj #4423, D502).
if __name__ == "__main__":
    failed = 0
    for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]:
        try:
            test()
            print(f"  PASS {test.__name__}")
        except (Exception, SystemExit) as exc:
            failed += 1
            print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
