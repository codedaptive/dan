# codechi:test zit
"""G1's walls readings, with the walls a fake standing in for dan.paths.walls: orchestrator_owns first, whole-repo lanes
by area, reference docs, lock files, and a code package folder refused to orc (SPEC v5.5 §18 step 3)."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.hooks.zone_guard.code_package_folder import code_package_folder
from dan.landing.queue.walls import (
    g1_outside_walls,
)
from dan.landing.queue import walls as queue_walls
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports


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


def outside(files, walls, zone_path):
    """The files g1_outside_walls puts outside the zone."""
    root = Path("/work")
    ports = queue_ports(root / "crates/x")
    ports.files.write_text(root / "crates/x/Cargo.toml", "")
    team = SimpleNamespace(m={}, zones={"mootx01": [zone_path], "crates": ["crates/x"]}, manifest=root / "sample.toml")
    ports.files.write_text(team.manifest, "")
    ports.guard_walls = lambda *_: walls
    ports.stamp_cut_paths = lambda *_: set()
    ports.code_package_folder = code_package_folder
    return g1_outside_walls(team, {"wo": "w", "zone": walls.zone if walls else "mootx01", "tree": str(root)}, files, ports=ports)


@pytest.mark.parametrize("files,walls,zone_path,expected", [
    pytest.param(["apps/mootx01/Cargo.toml", "Cargo.lock"], FakeWalls(locks={"Cargo.lock"}), "apps/mootx01",
                 [], id="allowed"),
    pytest.param(["apps/mootx01/x.rs", "Package.resolved"], FakeWalls(), "apps/mootx01",
                 ["Package.resolved"], id="owned-by-orchestrator"),
    pytest.param(["apps/mootx01/x.rs", "Cargo.lock", "Cargo.toml"], FakeWalls(locks={"Cargo.lock"}), "apps/mootx01",
                 ["Cargo.toml"], id="other-outside"),
    pytest.param(["apps/mootx01/x.rs", "Cargo.lock"], None, "apps/mootx01",
                 ["Cargo.lock"], id="unreadable-walls"),
    pytest.param(["other/x.py"], FakeWalls(walled=True), ".",
                 ["other/x.py"], id="whole-repo-other-lane"),
    pytest.param(["own/x.py"], FakeWalls(walled=True, area={"own/x.py"}), ".", [],
                 id="whole-repo-own-area"),
    pytest.param(["docs/reference/OTHER_SPEC.md"],
                 FakeWalls(walled=True, area={"docs/reference/OTHER_SPEC.md"},
                           claims={"docs/reference/OTHER_SPEC.md": ("lane", "other")}), ".",
                 ["docs/reference/OTHER_SPEC.md"], id="whole-repo-other-reference-doc"),
    pytest.param(["apps/mootx01/x"], FakeWalls(orchestrator={"apps/mootx01/x"}), "apps/mootx01",
                 ["apps/mootx01/x"], id="orchestrator-owned-inside-zone"),
    pytest.param(["notes/MOOTX01_SPEC.md"], FakeWalls(zone_docs=["notes/MOOTX01_SPEC.md"]), "apps/mootx01",
                 ["notes/MOOTX01_SPEC.md"], id="non-reference-zone-doc"),
    pytest.param(["docs/reference/MOOTX01_SPEC.md"], FakeWalls(docs={"docs/reference/MOOTX01_SPEC.md"}),
                 "apps/mootx01", [], id="reference-zone-doc"),
    pytest.param(["crates/x/src/lib.rs"], FakeWalls(zone="orc"), "apps/mootx01",
                 ["crates/x/src/lib.rs"], id="orc-code-package"),
    pytest.param(["README.md"], FakeWalls(zone="orc"), "apps/mootx01", [], id="orc-root-file"),
])
def test_g1_outside_walls(files, walls, zone_path, expected):
    assert outside(files, walls, zone_path) == expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_walls, 'guard_walls', 'stamp_cut_paths')


@pytest.mark.parametrize("wo,maker,messages,allowed", [
    ("docs-stamp-w", "codeteam-land", [True, True], True),
    ("docs-stamp-w", "codeteam-land", [True, False], False),
    ("docs-stamp-w", "codeteam-land", [], False),
    ("docs-stamp-w", "other", [True], False),
    ("revert-w", "codeteam-land", [True], False),
])
def test_stamp_cut_requires_all_three_marks(monkeypatch, wo, maker, messages, allowed):
    ports = queue_ports()
    docs = ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"]
    rec = dict(tree="/work", wo=wo, made_by=maker, stamp_docs=docs)
    monkeypatch.setattr(queue_walls, "own_commits", Mock(return_value=list(range(len(messages)))))
    monkeypatch.setattr(queue_walls, "out", Mock(side_effect=["tip"] + [
        "stamp\n\nMade-By: codeteam-land" if marked else "edit" for marked in messages]))
    assert queue_walls.stamp_cut_paths(object(), rec, ports=ports) == (set(docs) if allowed else set())


def test_stamp_exemption_stops_at_recorded_documents():
    ports = queue_ports("/tree/A")
    ports.files.write_text("/tree/A/Package.swift", "")
    ports.code_package_folder = code_package_folder
    ports.stamp_cut_paths = Mock(return_value={"A/docs/guide.md"})
    paths = ["A/docs/guide.md", "A/docs/other.md", "A/Sources/a.swift"]
    assert queue_walls.outside_walls(object(), dict(zone="orc", tree="/tree"), paths, ports=ports) == paths[1:]


@pytest.mark.parametrize("inputs,owner,expected", [
    (["src/input.toml"], (), ["other/file.py"]),
    ([], (), ["dist/output.json", "other/file.py"]),
    (["src/input.toml"], ("dist/output.json",), ["dist/output.json", "other/file.py"]),
])
def test_generated_output_requires_input_and_respects_owner(inputs, owner, expected):
    from dan.paths.walls import Walls

    ports = queue_ports("/tree")
    team = SimpleNamespace(m={}, zones={"app": ["src"]}, manifest=Path("/tree/team.toml"), c={}.get)
    ports.files.write_text(team.manifest, '[land]\ngenerated = { "dist/*.json" = ["src/*.toml"] }\n')
    ports.guard_walls = Mock(return_value=Walls("app", "src", (), {}, {}, owner, ("Cargo.toml",)))
    paths = [*inputs, "dist/output.json", "other/file.py", "Cargo.toml"]
    assert g1_outside_walls(team, dict(zone="app", tree="/tree"), paths, ports=ports) == expected
