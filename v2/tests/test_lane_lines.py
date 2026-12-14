"""lane_lines: the patrol's lines for one lane (D580's extraction from patrol.findings). Unit tests fake v1's
lane_states, awaited, landing and tree helpers as needed; live-tree cases also fake Path.is_dir and Path.resolve, with
literal paths and no tree on disk. The lines are the contract's literal strings."""
import os
import sys
import unittest

import pytest

from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import codeteam2.patrol as patrol  # noqa: E402
from codeteam2.lane_lines import lane_lines  # noqa: E402
from codeteam2.retired_work_orders import retired_work_orders
from codeteam2.program import v1  # noqa: E402

NOW = 1_000_000.0
T = object()
ONE, TWO = Path("/wo/alpha/one"), Path("/wo/alpha/two")
EXISTING = {"/wo/alpha/one", "/wo/alpha/two"}


class LaneLinesTests(unittest.TestCase):
    def lines(self, work, status, pending=None, landing=False, since=NOW - 1800, wake_mail=None):
        """work: (rows, active, dead, parked, queued); idle_min is 20, the lane quiet 30 min."""
        with patch.object(v1, "lane_states", return_value=(*work, {})) as lw, \
                patch.object(v1, "awaited", return_value=set()), \
                patch.object(v1, "_lead_paths", return_value=[]), \
                patch.object(v1, "landing", return_value=landing), \
                patch.object(v1, "PATROL_DEAD_MIN", 45):
            out = lane_lines(T, "alpha", {"r": 1}, status, {"alpha": {"state_since": since}}, pending or {}, NOW, 20,
                             **({"wake_mail": wake_mail} if wake_mail is not None else {}))
        lw.assert_called_once_with(T, "alpha", {"r": 1}, NOW, "")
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
                    self.assertTrue(any(kind in lines[0] for kind in patrol.WAKES))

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
    wo.mkdir()
    for name in files:
        (wo / name).touch()
    work = ([["q1", "queued", "-"]], [], [], 0, ["q1"], {})
    with patch.object(v1, "lane_states", return_value=work), \
            patch.object(v1, "awaited", return_value=set()), \
            patch.object(v1, "_lead_paths", return_value=[]), \
            patch.object(v1, "landing", return_value=False), \
            patch.object(v1, "PATROL_DEAD_MIN", 45):
        assert lane_lines(T, "alpha", {"r": 1}, {"alpha": "working"},
                          {"alpha": {"state_since": NOW - 180}}, {}, NOW, 20,
                          retired=retired_work_orders(tmp_path)) == expected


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
    work = (rows, ["w"] if verdict in ("active", "active-other") else [],
            ["w"] if verdict in ("dead", "dead-other") else [],
            2 if verdict == "mixed" else int(verdict in ("parked", "handed-other", "active-other", "dead-other")),
            queued, states)
    monkeypatch.setattr(v1, "lane_states", lambda *_: work)
    monkeypatch.setattr(v1, "awaited", lambda *_: set())
    monkeypatch.setattr(v1, "landing", lambda *_: False)
    monkeypatch.setattr(v1, "_lead_paths", lambda *_: [] if verdict in ("parked", "mixed") else [ONE])
    assert lane_lines(T, "alpha", {}, {"alpha": status}, {"alpha": {"state_since": NOW - 1800}}, {}, NOW, 20) == expected


@pytest.mark.parametrize("st, session", [
    pytest.param({"alpha": {"state_since": NOW - 1800, "transcript": "/p/s.jsonl"}}, "/p/s.jsonl", id="transcript"),
    pytest.param({"alpha": {"state_since": NOW - 1800}}, "", id="no-transcript-key"),
    pytest.param({"alpha": {"transcript": ""}}, "", id="empty-transcript"),
    pytest.param({"alpha": {"transcript": None}}, "", id="none-transcript"),
    pytest.param({}, "", id="no-lane-record"),
])
def test_lane_states_receives_lane_session(st, session):
    with patch.object(v1, "lane_states", return_value=([], [], [], 0, [], {})) as lw:
        lane_lines(T, "alpha", {"r": 1}, {"alpha": "working"}, st, {}, NOW, 20)
    lw.assert_called_once_with(T, "alpha", {"r": 1}, NOW, session)


# The lead states found in a transcript, with IDLE WITH WORK and SERIAL, are proven in
# integration/test_quiet_judges_lanes.py. A session record with no transcript finds no lead.
def test_dead_row_with_no_lead_found():
    rows = [["d1", "building", "tree-id"]]
    with patch.object(v1, "lane_states", return_value=(rows, [], ["d1"], 0, [], {})), \
            patch.object(v1, "awaited", return_value=set()), \
            patch.object(v1, "landing", return_value=False), \
            patch.object(v1, "_lead_paths", return_value=[ONE]):
        actual = lane_lines(T, "alpha", {}, {"alpha": "working"}, {"alpha": {"state_since": NOW - 1800}}, {}, NOW, 20)
    assert actual == ["alpha: LEAD NOT FOUND on d1: no helper of the lane's current session is named by its agent- token or names its folder"]


class PatrolLiveLaneLinesTests(unittest.TestCase):
    """Pure: no tree exists on disk. Path.is_dir answers True only for the trees in EXISTING, and Path.resolve only
    normalizes the path's spelling (os.path.normpath)."""
    def patrol(self, trees, active=(), records=None, state="working", activity=NOW - 180):
        rows = [[name, "building", "tree-id,-,"] for name in active]
        rows += [[name, "queued", "-"] for name in ("q1", "q2", "q3")]
        work = (rows, list(active), [], 0, ["q1", "q2", "q3"])
        if records is None:
            records = [{"wo": f"wo-{i}", "zone": "alpha", "tree": str(tree)}
                       for i, tree in enumerate(trees)]
        with patch.object(Path, "is_dir", lambda self: os.path.normpath(self) in EXISTING), \
                patch.object(Path, "resolve", lambda self: Path(os.path.normpath(self))), \
                patch.object(v1, "lane_states", return_value=(*work, {})), \
                patch.object(v1, "awaited", return_value=set()), \
                patch.object(v1, "landing", return_value=False), \
                patch.object(v1, "_lead_paths", return_value=trees[:1]), \
                patch.object(v1, "_landing_holds", return_value=False), \
                patch.object(v1, "_someone_inside", return_value=False), \
                patch.object(v1, "_last_activity", return_value=activity), \
                patch.object(v1, "PATROL_DEAD_MIN", 60):
            return lane_lines(T, "alpha", {"r": 1}, {"alpha": state},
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


if __name__ == "__main__":
    unittest.main()
