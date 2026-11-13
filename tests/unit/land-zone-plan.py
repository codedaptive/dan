#!/opt/homebrew/bin/python3 -u
"""Check landing zone test planning and environment settings."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_zone_plan", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class TeamStub:
    def __init__(self, root, lanes, zones, cfg, env=None):
        self.m = {"lanes": lanes, "env": env or {}}
        self.zones = zones
        self.cfg = cfg
        self.root = root
        self.dir = root / "land"
        self.manifest = root / "team.toml"

    def c(self, key, default):
        return self.cfg.get(key, default)


def test_whole_repo_lane_has_no_test_step():
    with tempfile.TemporaryDirectory() as tmp:
        REPO = Path(tmp)
        # The repo root holds a tests folder, so only the whole-repo rule keeps "." from being a test root.
        (REPO / "tests").mkdir()
        team = TeamStub(REPO, [{"name": "whole", "path": "."},
                               {"name": "aria-mcp-server", "path": "A"}],
                        {"whole": ["."], "aria-mcp-server": ["A"]}, {"check": "", "gates": ""})
        assert cl.zone_tests(team, str(REPO), "whole", "full") == []


def test_skipped_owned_folder_is_not_a_landing_step():
    with tempfile.TemporaryDirectory() as tmp:
        REPO = Path(tmp)
        (REPO / "A" / "tests" / "live").mkdir(parents=True)
        team = TeamStub(REPO, [{"name": "A", "path": "A", "owns": ["A/tests/live"]}],
                        {"A": ["A", "A/tests/live"]}, {"skip_tests": ["A/tests/*"], "test": "true"})
        steps = cl.zone_tests(team, str(REPO), "A", "land")
        assert [n for n, _ in steps] == ["tests A (A)"]


def test_landing_environment_defaults_to_unit_group():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        team = TeamStub(root, [], {}, {}, {"TMPDIR": str(root)})
        with patch.object(cl.subprocess, "run", side_effect=AssertionError("unexpected subprocess")):
            assert cl.team_env(team).get("GROUP") == "unit"


def test_team_environment_expands_root_home_and_tilde():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home"
        home.mkdir()
        team = TeamStub(root / "team", [], {}, {},
                        {"A": "{root}/moot/current", "B": "{home}/x", "C": "~/y", "TMPDIR": str(root)})
        with patch.dict(os.environ, {"HOME": str(home)}), \
                patch.object(cl.subprocess, "run", side_effect=AssertionError("unexpected subprocess")):
            env = cl.team_env(team)
        assert env["A"] == f"{team.root}/moot/current"
        assert env["B"] == f"{team.root}/team/x"
        assert env["C"] == str(home / "y")


def test_an_owned_folder_with_no_package_is_a_wall_not_a_test_root():
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        (tree / "apps" / "moot-mgr").mkdir(parents=True)
        (tree / "docs" / "specs" / "moot-mgr").mkdir(parents=True)
        (tree / "libs" / "SQLCipher").mkdir(parents=True)
        (tree / "libs" / "SQLCipher" / "Package.swift").write_text("")
        team = TeamStub(tree, [{"name": "moot-mgr", "path": "apps/moot-mgr",
                                "owns": ["docs/specs/moot-mgr", "libs/SQLCipher"]}],
                        {"moot-mgr": ["apps/moot-mgr", "docs/specs/moot-mgr", "libs/SQLCipher"]}, {})
        assert cl.test_folders(team, tree, "moot-mgr", "unit") == ["apps/moot-mgr", "libs/SQLCipher"]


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
