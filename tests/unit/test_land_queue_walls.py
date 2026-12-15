"""G1's walls readings, with the walls a fake standing in for dan.paths.walls. check_work_order lets a
zone's work order carry a lock file the zone guard lets every lane edit, and still refuses one the manifest's
orchestrator_owns names (R-3; Orc-Moot #4568, D540: a Rust work order that adds a dependency edge must commit the root
Cargo.lock its build regenerates, D431, and landing refused it as outside the zone). It also reads the walls as the zone
guard does (SPEC v5.5 §18 step 3, "Three readings of the walls"): orchestrator_owns first, whole-repo lanes by area,
reference docs, and a code package folder refused to orc. g1_outside_walls lets a receipt removal cross only when the
request's commit holds the receipt, and an accepted receipt's earlier tests list crosses. Git is never run:
the git ls-tree response is patched."""
import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.hooks.zone_guard.code_package_folder import code_package_folder
from dan.landing.queue.changes import check_work_order
from dan.landing.queue.walls import (
    g1_outside_walls,
)
from dan.model.process import Result
from dan.fakes.ccjin import Check, FakeReceiptJin
from dan.landing.queue import changes as queue_changes
from dan.landing.queue import walls as queue_walls
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports
from dan.zone.constants import REFUSED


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
    root = Path("/work")
    ports = queue_ports(root / "crates/x")
    ports.files.write_text(root / "crates/x/Cargo.toml", "")
    team = SimpleNamespace(m={}, zones={"mootx01": [zone_path], "crates": ["crates/x"]}, manifest=root / "sample.toml")
    ports.files.write_text(team.manifest, "")
    rec = {"wo": "w", "zone": walls.zone if walls else "mootx01", "tree": str(root)}
    ports.guard_walls = lambda *_: walls
    ports.stamp_cut_paths = lambda *_: set()
    ports.code_package_folder = code_package_folder
    team.c = lambda key, default: default
    def refuse(message, code=REFUSED):
        raise SystemExit(code, message)

    try:
        ports.out = lambda *_: ''
        ports.work_order_files = lambda *_: files
        ports.die = refuse
        ports.declares_doc_level = Mock(side_effect=AssertionError)
        return check_work_order(team, rec, ports=ports)
    except SystemExit as stop:
        code, message = stop.args
        listed = [line.strip() for line in message.splitlines() if line.startswith("  ")]
        if rec["zone"] == "orc":
            listed = [(line.split()[0], "crates" in re.findall(r"[\w-]+", line.partition(" ")[2])) for line in listed]
        return ("refused", code, listed)


@pytest.mark.parametrize("files,walls,zone_path,expected", [
    pytest.param(["apps/mootx01/Cargo.toml", "Cargo.lock"], FakeWalls(locks={"Cargo.lock"}), "apps/mootx01",
                 ["apps/mootx01/Cargo.toml", "Cargo.lock"], id="allowed"),
    pytest.param(["apps/mootx01/x.rs", "Package.resolved"], FakeWalls(), "apps/mootx01",
                 ("refused", REFUSED, ["Package.resolved"]), id="owned-by-orchestrator"),
    pytest.param(["apps/mootx01/x.rs", "Cargo.lock", "Cargo.toml"], FakeWalls(locks={"Cargo.lock"}), "apps/mootx01",
                 ("refused", REFUSED, ["Cargo.toml"]), id="other-outside"),
    pytest.param(["apps/mootx01/x.rs", "Cargo.lock"], None, "apps/mootx01",
                 ("refused", REFUSED, ["Cargo.lock"]), id="unreadable-walls"),
    pytest.param(["other/x.py"], FakeWalls(walled=True), ".",
                 ("refused", REFUSED, ["other/x.py"]), id="whole-repo-other-lane"),
    pytest.param(["own/x.py"], FakeWalls(walled=True, area={"own/x.py"}), ".", ["own/x.py"],
                 id="whole-repo-own-area"),
    pytest.param(["docs/reference/OTHER_SPEC.md"],
                 FakeWalls(walled=True, area={"docs/reference/OTHER_SPEC.md"},
                           claims={"docs/reference/OTHER_SPEC.md": ("lane", "other")}), ".",
                 ("refused", REFUSED, ["docs/reference/OTHER_SPEC.md"]), id="whole-repo-other-reference-doc"),
    pytest.param(["apps/mootx01/x"], FakeWalls(orchestrator={"apps/mootx01/x"}), "apps/mootx01",
                 ("refused", REFUSED, ["apps/mootx01/x"]), id="orchestrator-owned-inside-zone"),
    pytest.param(["notes/MOOTX01_SPEC.md"], FakeWalls(zone_docs=["notes/MOOTX01_SPEC.md"]), "apps/mootx01",
                 ("refused", REFUSED, ["notes/MOOTX01_SPEC.md"]), id="non-reference-zone-doc"),
    pytest.param(["docs/reference/MOOTX01_SPEC.md"], FakeWalls(docs={"docs/reference/MOOTX01_SPEC.md"}),
                 "apps/mootx01", ["docs/reference/MOOTX01_SPEC.md"], id="reference-zone-doc"),
    pytest.param(["crates/x/src/lib.rs"], FakeWalls(zone="orc"), "apps/mootx01",
                 ("refused", REFUSED, [("crates/x/src/lib.rs", True)]), id="orc-code-package"),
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
def test_g1_outside_walls_receipt_removal(zone, zone_path, files, committed, root_files, expected):
    receipt = "validation/jin/check/0123456789abcdef.json"
    tmp_path = Path("/request")
    ports = queue_ports((tmp_path / receipt).parent)
    ports.files.write_text(tmp_path / receipt, "{}")
    if files == ["validation/jin/check/tests-aaaaaaaaaaaaaaaa.txt"]:
        ports.files.write_text(tmp_path / receipt, json.dumps({"tests": {"list": "bbbbbbbbbbbbbbbb", "earlier_list": "aaaaaaaaaaaaaaaa"}}))
        ports.files.write_text(tmp_path / files[0], "test_one\n")
    manifest = tmp_path / "team.toml"
    ports.files.write_text(manifest, "")
    team = SimpleNamespace(m={}, zones={zone: [zone_path]}, manifest=manifest,
                           c=lambda key, default: root_files if key == "root_files" else default)
    ports.receipts = FakeReceiptJin(ports.clock, {"check": Check((), bool)})
    ports.receipts.run_checks(tmp_path)
    accepted = ports.receipts.latest["check"]
    ports.receipts.latest["check"] = "0123456789abcdef"
    ports.receipts.results["0123456789abcdef"] = ports.receipts.results.pop(accepted)
    git = Mock(return_value=SimpleNamespace(stdout=f"100644 blob {'a' * 40}\t{receipt}\n" if committed else ""))
    ports.find_tool = lambda _: ("ccjin", None)
    ports.git = git
    walls = FakeWalls()
    ports.guard_walls = lambda *_: walls
    assert g1_outside_walls(team, {'zone': zone, 'tree': str(tmp_path)}, files, ports=ports) == expected
    if root_files:
        assert ports.receipts.invocations == [(str(tmp_path), ["status", "--json"], None, None)]
    else:
        assert not ports.receipts.calls
    if files == ["validation/jin/check/fedcba9876543210.json"]:
        git.assert_called_once_with(str(tmp_path), "ls-tree", "HEAD", "validation/jin/check/", check=False)
    else:
        git.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_changes, 'declares_doc_level', 'die', 'out', 'work_order_files')
    isolate(monkeypatch, queue_walls, 'git', 'guard_walls', 'stamp_cut_paths')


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


@pytest.mark.parametrize("status", ["accepted", "stale", "invalid", "unreadable", "store-only"])
def test_receipt_crossing_uses_only_the_accepted_record_and_named_lists(status):
    root = Path("/tree")
    prefix = "validation/jin/a-check/"
    ports = queue_ports(root / prefix)
    stem = "0123456789abcdef"
    names = [f"{stem}.json", "tests-current.txt", "tests-earlier.txt", "tests-other.txt", "notes.txt",
             "fedcba9876543210.json"]
    paths = [prefix + name for name in names]
    for path in paths:
        ports.files.write_text(root / path, "{}")
    ports.files.write_text(root / paths[0], json.dumps({"tests": {"list": "current", "earlier_list": "earlier"}}))
    record = dict(id="A-Check", receipt=None if status == "invalid" else stem, in_store_only=status == "store-only",
                  verdict=status)
    response = b"unreadable" if status == "unreadable" else json.dumps({"checks": [record]}).encode()
    ports.find_tool = Mock(return_value=("ccjin", None))
    ports.receipts = FakeReceiptJin(ports.clock)
    ports.receipts.capture_error = Result(0, response)
    expected = set(paths[:3]) if status in ("accepted", "stale") else set()
    assert queue_walls.jin_receipts_passing(str(root), paths, ports=ports) == expected
