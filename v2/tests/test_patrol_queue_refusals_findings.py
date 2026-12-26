# codechi:test rit
"""Patrol delivery evidence from in-memory session, message, file and Git ports."""
import json
import unittest
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.fakes.mailstore import FakeMailStore
from dan.model.mail import FLAG_NO_WAKE
from dan.model.patrol import WAKES
from dan.patrol import findings as patrol
from dan.testing.patrol import patrol_inputs
from dan.testing.patrol_records import work_tree

NOW = 2_000_000_000.0


class PatrolCarriesRefusalTest(unittest.TestCase):
    def setUp(self):
        root = Path("/nonexistent-root")
        self.team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                                    manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                                    held=lambda k: False)
        self.ports = patrol_inputs(root, now=NOW)
        self.store = FakeMailStore(self.ports.clock, zone=UTC)

    def test_findings_carry_the_refusal_and_it_wakes(self):
        with patch("dan.patrol.findings.queue_refusals", return_value=["LANDING REFUSED: x"]) as refusals:
            lines = patrol.findings(self.ports, self.team, {"alpha": "working"}, {}, self.store, NOW)
        self.assertIn("LANDING REFUSED: x", lines)
        self.assertEqual(refusals.call_args.args, (self.ports.files, Path("/nonexistent-root/land"), 2_000_000_000.0))
        self.assertIn("LANDING REFUSED", WAKES)

    def test_findings_ignore_ride_and_broadcast_for_absent_mail(self):
        cases = (
            (False, []),
            (True, ["alpha: ABSENT WITH MAIL, waiting since 2026-11-09 12:20, not started"]),
        )
        for real_mail, expected in cases:
            with self.subTest(real_mail=real_mail):
                clock = self.ports.clock
                clock.wall_ns = int(datetime.fromisoformat("2026-11-09T12:00:00+00:00").timestamp() * 1e9)
                store = FakeMailStore(clock, zone=UTC)
                store.add("team", "sender", "NOTE", "alpha", "alpha", "ride", ride=True)
                clock.sleep(600)
                broadcast = store.add("team", "sender", "NOTE", "alpha", "alpha", "broadcast")
                store.mark(broadcast, "queued", note="no wake", flags=FLAG_NO_WAKE)
                if real_mail:
                    clock.sleep(600)
                    store.add("team", "sender", "NOTE", "alpha", "alpha", "real")
                lines = patrol.findings(self.ports, self.team, {}, {}, store, NOW)
                self.assertEqual([line for line in lines if "ABSENT WITH MAIL" in line], expected)

    def test_findings_unanswered_requests_skip_held_and_display_name_reply(self):
        lanes = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa")
        root, ports = self.team.t.root, self.ports
        ports.git.init(str(root))
        for date, message in (("2033-05-18T02:00:00+00:00", "wo-a (alpha)\n\nWork-Order: wo-a\nZone: alpha"),
                              ("2033-05-18T03:00:00+00:00", "wo-i (iota)\n\nWork-Order: wo-i\nZone: iota"),
                              ("2033-05-18T03:10:00+00:00", "land kqzvxyop (zone/kappa)")):
            ports.clock.wall_ns = int(datetime.fromisoformat(date).timestamp() * 1e9)
            ports.git.commit(str(root), message, allow_empty=True)
        wo_dir = root / "land" / "wo"
        ports.files.ensure_folder(wo_dir)
        tree = root / "existing-tree"
        ports.files.ensure_folder(tree)
        for wo, lane, path in (("wo-live", "zeta", tree), ("wo-missing", "eta", root / "missing-tree")):
            ports.files.write_text((wo_dir / f"{wo}.json"), json.dumps({"wo": wo, "zone": lane, "tree": str(path)}))
        team = SimpleNamespace(t=SimpleNamespace(root=root, repo=root, base="main", lab=False, m={}), dir=root,
                               manifest=self.team.manifest, team_json=lambda: {"lanes": {k: {} for k in lanes}},
                               held=lambda k: k == "beta",
                               session=lambda k: SimpleNamespace(key=k, display=f"Coord-{k}", agent=f"agent-{k}"))
        store = self.store
        ports.ledger.rows["epsilon"] = [["wo-x", "working", "-"]]
        ports.clock.wall_ns = int(datetime.fromisoformat("2033-05-18T02:33:20+00:00").timestamp() * 1e9)
        ids = {}
        for lane in lanes:
            ids[lane] = store.add("team", "Orc-X", "REQUEST", f"Coord-{lane}", lane, "Take this up")
            store.mark(ids[lane], "delivered")
        for sender, lane in (("Coord-gamma", "gamma"), ("coord-delta", "delta"), ("COORD-THETA", "theta")):
            reply = store.add("team", sender, "STATUS", "orc", "orc", f"Working on #{ids[lane]}")
            store.mark(reply, "delivered")
        lines = patrol.findings(ports, team, {}, {}, store, NOW)
        unanswered = [line for line in lines if "NOT TAKEN UP" in line]
        original = [line for line in unanswered if line.startswith(("alpha:", "beta:", "gamma:"))]
        tail = "2033-05-18 02:33, no ledger row, no lead, no landing, no lane message, no orchestrator answer"
        self.assertEqual(original, [f"alpha: REQUEST #{ids['alpha']} NOT TAKEN UP, delivered {tail}"])
        self.assertTrue(any(w in original[0] for w in WAKES))
        for lane, expected in (("delta", []), ("epsilon", []), ("zeta", []),
                               ("eta", [f"eta: REQUEST #{ids['eta']} NOT TAKEN UP, delivered {tail}"]),
                               ("theta", []), ("iota", []), ("kappa", [])):
            with self.subTest(lane=lane):
                self.assertEqual([line for line in unanswered if line.startswith(f"{lane}:")], expected)


@pytest.mark.parametrize("case, not_taken_up, team_idle, covered_kept", [
    pytest.param("covered", True, False, True, id="covered-rowless"),
    pytest.param("unpicked", False, True, False, id="unpicked"),
    pytest.param("unstarted", False, True, False, id="unstarted"),
    pytest.param("queued", False, False, False, id="covered-queued"),
    pytest.param("held", False, False, False, id="covered-held"),
])
def test_findings_unanswered_request_with_covered_tree(case, not_taken_up, team_idle, covered_kept):
    root = Path("/team")
    tree = root / "wo/alpha/repair"
    ports = patrol_inputs(root / "land/wo", now=NOW)
    team = SimpleNamespace(t=SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": True}}),
                           dir=root, data=SimpleNamespace(assistants={}), manifest="demo.toml",
                           team_json=lambda: {"lanes": {"alpha": {}}}, halted=lambda: False,
                           held=lambda key: False,
                           session=lambda key: SimpleNamespace(display=f"Coord-{key}", agent=f"agent-{key}"))
    repo = str(tree)
    base = work_tree(ports, tree, NOW - 7200, commits=0)
    ports.git.create_branch(repo, "zone/alpha", base)
    ports.git.checkout(repo, "zone/alpha")
    ports.git.working(repo).files["change"] = b"same patch"
    ports.git.stage(repo)
    ports.git.commit(repo, "zone change")
    ports.git.checkout(repo, base, detached=True)
    if case != "unstarted":
        ports.git.working(repo).files["change"] = b"other patch" if case == "unpicked" else b"same patch"
        ports.git.stage(repo)
        ports.git.commit(repo, "work change")
    rec = {"wo": "repair", "zone": "alpha", "tree": str(tree), "v55": True}
    if case == "queued":
        rec["queued"] = "2033-05-18T00:00:00+00:00"
    if case == "held":
        rec["held"] = {"at": "2033-05-18T00:00:00+00:00", "because": "waiting"}
    ports.files.write_text(root / "land/wo/repair.json", json.dumps(rec))
    store = FakeMailStore(ports.clock, zone=UTC)
    ports.clock.wall_ns = int((NOW - 7200) * 1e9)
    mid = store.add("team", "orc", "REQUEST", "Coord-alpha", "alpha", "Take this up")
    store.mark(mid, "delivered")
    ports.clock.wall_ns = int(NOW * 1e9)
    lines = patrol.findings(ports, team, {"alpha": "idle"},
                            {"alpha": {"state_since": NOW - 7200, "worked_at": NOW - 7200}}, store, NOW)
    assert any(line.startswith(f"alpha: REQUEST #{mid} NOT TAKEN UP") for line in lines) is not_taken_up
    assert any(line.startswith("TEAM IDLE WITH WORK") for line in lines) is team_idle
    assert any("covered, kept" in line for line in lines) is covered_kept


@pytest.mark.parametrize("token", ["ASLEEP WITH WORK", "STALLED WORK ORDER"])
@pytest.mark.parametrize("mail, expected", [("none", True), ("no-wake", True), ("ride", True), ("waking", False)])
def test_findings_work_lines_with_non_waking_mail(token, mail, expected):
    root = Path("/team")
    team = SimpleNamespace(t=SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": True}}),
                           dir=root, manifest="demo.toml", team_json=lambda: {"lanes": {"core": {}}},
                           held=lambda key: False)
    wo = root / "land/wo"
    ports = patrol_inputs(wo, now=NOW)
    ports.ledger.rows["core"] = [["repair", "queued", "-"]]
    tree = root / "wo/core/repair"
    base = work_tree(ports, tree, NOW - 7200)
    ports.files.write_text(wo / "repair.json", json.dumps({
        "wo": "repair", "zone": "core", "tree": str(tree), "base": base}))
    store = FakeMailStore(ports.clock)
    if mail != "none":
        mid = store.add("team", "sender", "NOTE", "core", "core", "message", ride=mail == "ride")
        if mail == "no-wake":
            store.mark(mid, "queued", flags=FLAG_NO_WAKE)

    lines = patrol.findings(ports, team, {}, {}, store, NOW)
    assert any(f"core: {token}" in line for line in lines) is expected
