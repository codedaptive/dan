#!/opt/homebrew/bin/python3 -u
"""Landing gives a zone from a manifest glob the reference docs zone-docs.json names for its folder, as the zone guard
does (moot #3924, 2026-11-12: mootx01 is apps/* and INSTALLER_INTERFACE.md is its by zone-docs.json, but landing built
its walls with an empty zone and refused the doc).
Zone integration (rule 11; codeteam-jj Nagatha via #4574, D543): codeteam-land's guard_walls with the real
lane_walls, both the zone lane's files, on real temp files; and g1_outside_walls' drop of a generated file whose
input the same change edits (SPEC v5.5 §18) unless the manifest's orchestrator_owns names it."""
import importlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")

ROOT = Path(__file__).resolve().parents[3]
cl = setup.load_entry("cl_glob_walls")

DOCS = ("docs/reference/INSTALLER_INTERFACE.md", "docs/_public/reference/INSTALLER_INTERFACE.md")


def team(d, lanes, zones):
    root = Path(d)
    (root / "team").mkdir()
    (root / "team" / "team.json").write_text(json.dumps({"lanes": {}}))
    manifest = root / "t.toml"
    manifest.write_text("")
    return SimpleNamespace(m={"lanes": lanes}, zones=zones, root=root, manifest=manifest)


def zone_docs(home, mapping):
    """codeteam_home with its own zone/zone-docs.json, so the test does not depend on the repo's map."""
    home = Path(home)
    (home / "zone").mkdir()
    (home / "zone" / "zone-docs.json").write_text(json.dumps(mapping))
    (home / "share").symlink_to(ROOT / "share")
    return home


def test_a_glob_zone_owns_the_docs_zone_docs_names_for_its_folder():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as h:
        home = zone_docs(h, {"INSTALLER": "apps/mootx01"})
        with patch.object(cl, "HERE", home / "bin"):
            t = team(d, [{"glob": "apps/*", "role": "zone"}],
                     {"mootx01": ["apps/mootx01"], "moot-mgr": ["apps/moot-mgr"]})
            walls = cl.guard_walls(t, "mootx01")
            assert walls is not None
            assert walls.zone == "apps/mootx01", walls.zone
            for f in DOCS:
                assert walls.owns_doc(f), f
            assert not any(cl.guard_walls(t, "moot-mgr").owns_doc(f) for f in DOCS)


def test_a_named_lane_keeps_its_own_path():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as h:
        home = zone_docs(h, {"INSTALLER": "apps/mootx01"})
        with patch.object(cl, "HERE", home / "bin"):
            t = team(d, [{"name": "tooling", "path": ".", "owns": ["tools"], "role": "zone"}], {"tooling": ["tools"]})
            assert cl.guard_walls(t, "tooling").zone == "."


def test_the_walls_landing_reads_allow_a_root_lock_unless_the_orchestrator_owns_it():
    """Orc-Moot #4568, D540: check_work_order asks these walls whether a lock file may land with a zone's change."""
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as h:
        home = zone_docs(h, {})
        with patch.object(cl, "HERE", home / "bin"):
            t = team(d, [{"glob": "apps/*", "role": "zone"}], {"mootx01": ["apps/mootx01"]})
            assert cl.guard_walls(t, "mootx01").lockfile("Cargo.lock")
            t.manifest.write_text('orchestrator_owns = ["Cargo.lock"]\n')
            walls = cl.guard_walls(t, "mootx01")
            assert (walls.lockfile("Cargo.lock"), walls.lockfile("apps/mootx01/Cargo.lock")) == (False, True)


@pytest.mark.parametrize(
    "files, orchestrator_owns, expected",
    [
        pytest.param(["src/input.toml", "dist/output.json"], [], [], id="input-and-generated"),
        pytest.param(["dist/output.json"], [], ["dist/output.json"], id="generated-alone"),
        pytest.param(["src/input.toml", "dist/output.json"], ["dist/output.json"],
                     ["dist/output.json"], id="orchestrator-owned"),
        pytest.param(["src/input.toml", "dist/output.json", "other/file.py"], [], ["other/file.py"],
                     id="other-outside"),
    ],
)
def test_g1_outside_walls_generated_crossing(tmp_path, files, orchestrator_owns, expected):
    root = tmp_path / "root"
    home = tmp_path / "home"
    root.mkdir()
    home.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    zone_docs(home, {})
    t = team(root, [{"name": "tooling", "path": "src", "owns": ["src"], "role": "zone"}],
             {"tooling": ["src"]})
    t.manifest.write_text(
        f"orchestrator_owns = {json.dumps(orchestrator_owns)}\n"
        '[land]\ngenerated = { "dist/*.json" = ["src/*.toml"] }\n'
    )
    with patch.object(cl, "HERE", home / "bin"):
        assert cl.g1_outside_walls(t, {"zone": "tooling", "tree": str(root)}, files) == expected


if __name__ == "__main__":
    test_a_glob_zone_owns_the_docs_zone_docs_names_for_its_folder()
    test_a_named_lane_keeps_its_own_path()
    test_the_walls_landing_reads_allow_a_root_lock_unless_the_orchestrator_owns_it()
    print("all passed")
