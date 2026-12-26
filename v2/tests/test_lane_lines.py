# codechi:test rit
"""Exact lane findings from in-memory session, worktree and ledger evidence."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.model.patrol import WAKES, LaneStates
from dan.patrol.lane_lines import lane_lines
from dan.patrol.retired_work_orders import retired_work_orders
from dan.testing.patrol import patrol_inputs

NOW = 1_000_000.0
T = SimpleNamespace(m={}, root=Path("/"))
ONE, TWO = Path("/wo/alpha/one"), Path("/wo/alpha/two")


class LaneLinesTests(unittest.TestCase):
    def lines(self, work, status, pending=None, landing=False, since=NOW - 1800, wake_mail=None):
        """work: (rows, active, dead, parked, queued); idle_min is 20, the lane quiet 30 min."""
        ports = patrol_inputs()
        team = SimpleNamespace(m={"land": {"enabled": landing}}, root=T.root)
        with patch.object(ports.ledger, "lane_states", return_value=LaneStates(*work, {})) as lw:
            out = lane_lines(ports, team, "alpha", {"r": 1}, status, {"alpha": {"state_since": since}}, pending or {}, NOW, 20,
                             **({"wake_mail": wake_mail} if wake_mail is not None else {}))
        lw.assert_called_once_with(team, "alpha", {"r": 1}, NOW, "")
        return out

    def test_absent_with_waiting_wake_mail(self):
        cases = [
            ("absent without rows", ([], [], [], 0, []), {}, {"alpha": 2},
             {"alpha": ["1970-01-12T13:16:40+00:00", "1970-01-12T13:40:00+00:00"]},
             ["alpha: ABSENT WITH MAIL, waiting since 1970-01-12 13:16, not started"], True),
            ("absent with queued row", ([["row", "building", "-"]], [], [], 0, ["q1"]), {}, {"alpha": 3},
             {"alpha": ["1970-01-12T13:16:40+00:00"]},
             ["alpha: ABSENT WITH MAIL, waiting since 1970-01-12 13:16, not started"], False),
            ("absent with fresh mail", ([], [], [], 0, []), {}, {"alpha": 1},
             {"alpha": ["1970-01-12T13:41:40+00:00"]}, [], False),
            ("awake with old mail", ([], [], [], 0, []), {"alpha": "idle"}, {"alpha": 1},
             {"alpha": ["1970-01-12T13:16:40+00:00"]}, [], False),
        ]
        for name, work, status, pending, wake_mail, expected, wakes in cases:
            with self.subTest(case=name):
                lines = self.lines(work, status, pending=pending, wake_mail=wake_mail)
                self.assertEqual(lines, expected)
                if wakes:
                    self.assertTrue(any(kind in lines[0] for kind in WAKES))

    def test_no_rows_gives_no_lines(self):
        self.assertEqual(self.lines(([], [], ["d1"], 2, ["q1", "q2"]), {}), [])

    def test_an_idle_lane_with_queued_work(self):
        self.assertEqual(self.lines(([["row", "building", "-"]], [], [], 0, ["q1", "q2", "q3", "q4"]), {"alpha": "idle"}),
                         ["alpha: IDLE WITH WORK, idle 30 min, 4 queued (q1, q2, q3)"])

    def test_an_idle_lane_with_mail_waiting_is_not_named(self):
        self.assertEqual(self.lines(([["row", "building", "-"]], [], [], 0, ["q1"]), {"alpha": "idle"}, pending={"alpha": 1}), [])

    def test_an_absent_lane_with_mail_waiting_is_not_asleep(self):
        self.assertEqual(self.lines(([["row", "building", "-"]], [], [], 0, ["q1"]), {}, pending={"alpha": 2}), [])

    def test_serial_names_four_queued(self):
        self.assertEqual(self.lines(([["row", "building", "-"]], ["a1"], [], 0, ["q1", "q2", "q3", "q4", "q5"]), {"alpha": "working"}),
                         ["alpha: SERIAL, 1 lead running and 5 queued (q1, q2, q3, q4); start a lead now for each of the 5 queued"])

    def test_serial_silent_when_running_equals_queued(self):
        self.assertEqual(self.lines(([["row", "building", "-"]], ["a1", "a2"], [], 0, ["q1", "q2"]), {"alpha": "working"}), [])

    def test_parked_rows_elsewhere(self):
        self.assertEqual(self.lines(([["row", "building", "-"]], [], [], 1, []), {"alpha": "working"}),
                         ['alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue '
                          'them (a row that waits on purpose: stage it "waits for <what>"; a '
                          'running lead\'s row names its tree)'])

    def test_serial_comes_before_parked_rows(self):
        self.assertEqual(self.lines(([["row", "building", "-"]], [], [], 1, ["q1", "q2"]), {"alpha": "working"}, landing=True),
                         ["alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
                          'alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue '
                          'them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row '
                          'names its tree)'])

    def test_parked_rows_come_before_asleep(self):
        self.assertEqual(self.lines(([["row", "building", "-"]], [], [], 3, ["q1"]), {}, landing=True),
                         ['alpha: 3 ledger row(s) past queued with no live lead for a day or more; close or requeue '
                          'them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row '
                          'names its tree)',
                          "alpha: ASLEEP WITH WORK, 1 queued and no mail to wake it"])


@pytest.mark.parametrize("files,expected", [
    pytest.param(["q1.retired.json"], [], id="retired"),
    pytest.param(["q1.retired.json", "q1.json"],
                 ["alpha: SERIAL, 0 lead running and 1 queued (q1); start a lead now for each of the 1 queued"],
                 id="live-record"),
    pytest.param([".scratch-docs-seat-agent-test-save.sh.lead"],
                 ["alpha: SERIAL, 0 lead running and 1 queued (q1); start a lead now for each of the 1 queued"],
                 id="non-work-order"),
])
def test_lane_lines_serial_ignores_retired_work_orders(tmp_path, files, expected):
    wo = tmp_path / "wo"
    ports = patrol_inputs(wo)
    for name in files:
        ports.files.write_text(wo / name, "")
    ports.ledger.rows["alpha"] = [["q1", "queued", "-"]]
    assert lane_lines(ports, T, "alpha", {"r": 1}, {"alpha": "working"},
                          {"alpha": {"state_since": NOW - 180}}, {}, NOW, 20,
                          retired=retired_work_orders(ports.files, tmp_path)) == expected


Q1, Q2, Q3 = (Path("/wo/alpha") / q for q in ("q1", "q2", "q3"))


def serial(running, queued):
    return [f"alpha: SERIAL, {running} lead running and {len(queued)} queued ({', '.join(queued)}); "
            f"start a lead now for each of the {len(queued)} queued"]


@pytest.mark.parametrize("queued,held,leads,status,since,expected", [
    pytest.param(["q1"], {Q1}, {}, "working", NOW - 180, [], id="joined-row"),
    pytest.param(["q1", "q2"], set(), {Q1: NOW - 180}, "working", NOW - 180, [], id="lead-runs"),
    pytest.param(["q1", "q2", "q3"], {Q1}, {Q2: NOW - 180, Q3: NOW - 180}, "working", NOW - 180, [],
                 id="joined-and-two-leads-run"),
    pytest.param(["q1", "q2", "q3"], {Q1}, {}, "working", NOW - 180, serial(0, ["q2", "q3"]),
                 id="joined-row-not-named"),
    pytest.param(["q1", "q2", "q3"], set(), {Q1: NOW - 180}, "working", NOW - 180, serial(1, ["q2", "q3"]),
                 id="running-row-not-named"),
    pytest.param(["q1", "q2"], set(), {Q1: NOW - 7200}, "working", NOW - 180, serial(0, ["q1", "q2"]),
                 id="lead-not-at-work"),
    pytest.param(["q1", "q2"], set(), {}, "working", NOW - 180, serial(0, ["q1", "q2"]), id="no-work-order"),
    pytest.param(["q1"], {Q1}, {}, "idle", NOW - 1800, [], id="idle-joined-row"),
    pytest.param(["q1"], {Q1}, {}, None, NOW - 180, [], id="asleep-joined-row"),
])
def test_lane_lines_queued_rows_held_or_led(queued, held, leads, status, since, expected):
    ports = patrol_inputs(Q1, Q2, Q3)
    ports.ledger.rows["alpha"] = [[q, "queued", "-"] for q in queued]
    ports.ledger.held.update(held)
    ports.ledger.activity.update(leads)
    records = [{"wo": tree.name, "zone": "alpha", "tree": str(tree)} for tree in leads]
    assert lane_lines(ports, T, "alpha", {"r": 1}, {"alpha": status} if status else {},
                      {"alpha": {"state_since": since}}, {}, NOW, 20, records=records) == expected


@pytest.mark.parametrize("verdict,status,expected", [
    pytest.param("same-files", "working", ["alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"], id="queued-same-trees"),
    pytest.param("single-queued", "working", ["alpha: SERIAL, 0 lead running and 1 queued (q1); start a lead now for each of the 1 queued"], id="single-queued"),
    pytest.param("parked", "working", ["alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"], id="wait-parked"),
    pytest.param("active", "working", ["alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"], id="wait-active"),
    pytest.param("dead", "idle", [], id="wait-dead"),
    pytest.param("mixed", "working", [
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
        'alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue '
        'them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row names its tree)',
    ], id="wait-and-other-parked"),
    pytest.param("handed-other", "working", [
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
        'alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue '
        'them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row names its tree)',
    ], id="wait-handed-back-and-other-parked"),
    pytest.param("active-other", "working", [
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
        'alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue '
        'them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row names its tree)',
    ], id="wait-active-and-other-parked"),
    pytest.param("dead-other", "working", [
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
        'alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue '
        'them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row names its tree)',
    ], id="wait-dead-and-other-parked"),
])
def test_lane_lines_skips_nonlanding_waits(monkeypatch, verdict, status, expected):
    queued = [] if verdict == "dead" else ["q1"] if verdict == "single-queued" else ["q1", "q2"]
    rows = [["w", "waits for review", "tree-id"]] + [
        [q, "queued", "same-tree" if verdict == "same-files" else "-"] for q in queued]
    if verdict in ("mixed", "handed-other", "active-other", "dead-other"):
        rows.append(["other", "building", "-"])
    states = {"w": [("id", "not found", "", "")] if verdict in ("active", "active-other") else
              [("id", "handed back", "", "")] if verdict == "handed-other" else
              [("id", "dead", "", "")] if verdict == "dead-other" else []}
    if verdict in ("mixed", "handed-other", "active-other", "dead-other"):
        states["other"] = []
    # Feed the historical classifications too, even though v1 now skips waiting rows.
    work = LaneStates(
        rows, ["w"] if verdict in ("active", "active-other") else [],
        ["w"] if verdict in ("dead", "dead-other") else [],
        2 if verdict == "mixed" else int(verdict in ("parked", "handed-other", "active-other", "dead-other")),
        queued, states)
    ports = patrol_inputs()
    monkeypatch.setattr(ports.ledger, "lane_states", lambda *args: work)
    if verdict not in ("parked", "mixed"):
        ports.ledger.paths["alpha", "tree-id"] = ONE
    assert lane_lines(ports, T, "alpha", {}, {"alpha": status}, {"alpha": {"state_since": NOW - 1800}}, {}, NOW, 20) == expected


@pytest.mark.parametrize("st, session", [
    pytest.param({"alpha": {"state_since": NOW - 1800, "transcript": "/p/s.jsonl"}}, "/p/s.jsonl", id="transcript"),
    pytest.param({"alpha": {"state_since": NOW - 1800}}, "", id="no-transcript-key"),
    pytest.param({"alpha": {"transcript": ""}}, "", id="empty-transcript"),
    pytest.param({"alpha": {"transcript": None}}, "", id="none-transcript"),
    pytest.param({}, "", id="no-lane-record"),
])
def test_lane_states_receives_lane_session(st, session):
    ports = patrol_inputs()
    with patch.object(ports.ledger, "lane_states", return_value=LaneStates([], [], [], 0, [], {})) as lw:
        lane_lines(ports, T, "alpha", {"r": 1}, {"alpha": "working"}, st, {}, NOW, 20)
    lw.assert_called_once_with(T, "alpha", {"r": 1}, NOW, session)


# The lead states found in a transcript, with IDLE WITH WORK and SERIAL, are proven in
# test_quiet_judges_lanes.py. A session record with no transcript finds no lead.
def test_dead_row_with_no_lead_found(monkeypatch):
    rows = [["d1", "building", "tree-id"]]
    ports = patrol_inputs()
    monkeypatch.setattr(ports.ledger, "lane_states", lambda *args: LaneStates(rows, [], ["d1"], 0, [], {}))
    ports.ledger.paths["alpha", "tree-id"] = ONE
    actual = lane_lines(ports, T, "alpha", {}, {"alpha": "working"}, {"alpha": {"state_since": NOW - 1800}}, {}, NOW, 20)
    assert actual == ["alpha: LEAD NOT FOUND on d1: no helper of the lane's current session is named by its agent- token or names its folder"]


class PatrolLiveLaneLinesTests(unittest.TestCase):
    """Resolve equivalent spellings against two in-memory worktrees."""
    def patrol(self, trees, active=(), records=None, state="working", activity=NOW - 180):
        rows = [[name, "building", "tree-id,-,"] for name in active]
        rows += [[name, "queued", "-"] for name in ("q1", "q2", "q3")]
        if records is None:
            records = [{"wo": f"wo-{i}", "zone": "alpha", "tree": str(tree)}
                       for i, tree in enumerate(trees)]
        ports = patrol_inputs(ONE, TWO)
        ports.ledger.rows["alpha"] = rows
        ports.ledger.activity.update({tree: activity for tree in trees})
        if trees:
            ports.ledger.paths["alpha", "tree-id"] = trees[0]
        return lane_lines(ports, T, "alpha", {"r": 1}, {"alpha": state},
                              {"alpha": {"state_since": NOW - 1800}}, {}, NOW, 20, records=records)

    def test_patrollive_two_live_leads_with_three_queued_report_serial(self):
        self.assertEqual(self.patrol([ONE, TWO]),
                         ["alpha: SERIAL, 2 lead running and 3 queued (q1, q2, q3); start a lead now for each of the 3 queued"])

    def test_patrollive_two_quiet_open_trees_still_report_serial(self):
        self.assertEqual(self.patrol([ONE, TWO], activity=NOW - 7200),
                         ["alpha: SERIAL, 0 lead running and 3 queued (q1, q2, q3); start a lead now for each of the 3 queued"])

    def test_patrollive_queued_work_order_does_not_count(self):
        records = [{"wo": "wo-one", "zone": "alpha", "tree": str(ONE), "queued": True}]
        self.assertEqual(self.patrol([ONE], records=records),
                         ["alpha: SERIAL, 0 lead running and 3 queued (q1, q2, q3); start a lead now for each of the 3 queued"])

    def test_patrollive_ledger_tree_and_work_order_count_once(self):
        records = [{"wo": "wo-one", "zone": "alpha", "tree": "/wo/alpha/two/../one"}]
        self.assertEqual(self.patrol([ONE], active=["ledger-lead"], records=records),
                         ["alpha: LEAD NOT FOUND on ledger-lead: no helper of the lane's current session is named by its agent- token or names its folder",
                          "alpha: SERIAL, 1 lead running and 3 queued (q1, q2, q3); start a lead now for each of the 3 queued"])

    def test_patrollive_idle_lane_with_open_tree_is_not_idle_with_work(self):
        self.assertEqual(self.patrol([ONE], state="idle"), [])
