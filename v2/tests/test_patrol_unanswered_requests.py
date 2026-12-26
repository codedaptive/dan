# codechi:test rit
"""Unanswered delivered requests are reported when a lane has not taken up work."""
import unittest
from datetime import datetime

from dan.policy.unanswered_requests import unanswered_requests


class UnansweredRequestsTest(unittest.TestCase):
    def test_unanswered_requests(self):
        now = datetime.fromisoformat("2026-11-22T14:30:00-06:00").timestamp()
        request = {"id": 9001, "sender": "Orc-Codeteam-jj", "kind": "REQUEST",
                   "recipient": "Coord-folders", "target": "folders", "body": "Please take this up",
                   "state": "delivered", "delivered_at": "2026-11-22T07:25:00-06:00"}
        status = {"id": 8998, "sender": "Coord-folders", "kind": "STATUS", "recipient": "orc",
                  "target": "orc", "body": "Finished #8990", "state": "delivered",
                  "delivered_at": "2026-11-22T05:42:00-06:00"}
        older = {**request, "id": 8999, "delivered_at": "2026-11-22T06:10:00-06:00"}
        tail = ", no ledger row, no lead, no landing, no lane message, no orchestrator answer"
        line = ["folders: REQUEST #9001 NOT TAKEN UP, delivered 2026-11-22 07:25" + tail]
        landed = datetime.fromisoformat("2026-11-22T08:25:00-06:00").timestamp()
        cases = (
            ("replay", [request, status], "absent", None, False, (), line),
            ("broadcast", [{**request, "recipient": "all"}, status], "absent", None, False, (), []),
            ("v5.4 landing", [request, status], "absent", None, False,
             ((landed, "folder-work (folders)\n\nlog text\n\nWork-Order: folder-work\nZone: folders\n"),), []),
            ("landing before delivery", [request, status], "absent", None, False,
             ((datetime.fromisoformat("2026-11-22T06:55:00-06:00").timestamp(), "Zone: folders"),), line),
            ("zone publish", [request, status], "absent", None, False,
             ((landed, "land ywvlwusrkxyvkzzwqswunpurkotykoyk (folders)"),), []),
            ("request-folder publish", [request, status], "absent", None, False,
             ((landed, "land skypsrssuvqkzxryoqtryozorplysppu (folders/rwt-docs-srwkvyxv-clean-build)"),), []),
            ("dead zone form", [request, status], "absent", None, False,
             ((landed, "land kqzvxyop (zone/folders)"),), line),
            ("other zone", [request, status], "absent", None, False,
             ((landed, "land kqzvxyop (orc)"),), line),
            ("other zone request-folder", [request, status], "absent", None, False,
             ((landed, "land kqzvxyop (orc/rwt-x)"),), line),
            ("prefix lane", [request, status], "absent", None, False,
             ((landed, "land kqzvxyop (foldersx)"),), line),
            ("docs subject", [request, status], "absent", None, False,
             ((landed, "docs: land docs-follow-157"),), line),
            ("loop subject", [request, status], "absent", None, False,
             ((landed, "loop: M4 scheduler on hc terminals (set m4-scheduler)"),), line),
            ("orc subject", [request, status], "absent", None, False,
             ((landed, "orc: herdr-core and branch-flow spec changes"),), line),
            ("later lane message", [request, status, {**status, "id": 9003, "sender": "COORD-FOLDERS"}],
             "absent", None, False, (), []),
            ("orchestrator answer", [request, status, {**status, "id": 9003, "sender": "Orc-Codeteam-jj",
                                                        "body": "Cancelled #9001"}], "absent", None, False, (), []),
            ("orchestrator message without id", [request, status, {**status, "id": 9003,
             "sender": "Orc-Codeteam-jj", "body": "Working on it"}], "absent", None, False, (), line),
            ("orchestrator answer before request", [request, status, {**status, "id": 8997,
             "sender": "Orc-Codeteam-jj", "body": "Cancelled #9001"}], "absent", None, False, (), line),
            ("work exists", [request, status], "absent", None, True, (), []),
            ("working", [request, status], "working", now - 3600, False, (), []),
            ("recent delivery", [{**request, "delivered_at": "2026-11-22T14:20:00-06:00"}],
             "absent", None, False, (), []),
            ("over 24 hours", [{**request, "delivered_at": "2026-11-21T14:29:00-06:00"}],
             "absent", None, False, (), []),
            ("oldest", [request, status, older], "absent", None, False, (),
             ["folders: REQUEST #8999 NOT TAKEN UP, delivered 2026-11-22 06:10" + tail]),
            ("idle", [request, status], "idle", now - 1200, False, (), line),
        )
        for name, rows, state, since, has_work, commits, expected in cases:
            with self.subTest(case=name):
                self.assertEqual(unanswered_requests("folders", ("folders", "Coord-folders", "agent-folders"),
                                                     rows, state, since, has_work, now, 20,
                                                     orc_names=("orc", "Orc-Codeteam-jj", "agent-orc"),
                                                     commits=commits), expected)
