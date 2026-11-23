"""Unanswered delivered requests are reported when a lane has not taken up work."""
import unittest
from datetime import datetime

from codeteam2.patrol import unanswered_requests


class UnansweredRequestsTest(unittest.TestCase):
    def test_unanswered_requests(self):
        now = datetime.fromisoformat("2026-11-22T14:30:00-06:00").timestamp()
        request = {"id": 9001, "sender": "Orc-Codeteam-jj", "kind": "REQUEST",
                   "recipient": "Coord-folders", "target": "folders", "body": "Please take this up",
                   "state": "delivered", "delivered_at": "2026-11-22T07:25:00-06:00"}
        status = {"id": 9002, "sender": "Coord-folders", "kind": "STATUS", "recipient": "orc",
                  "target": "orc", "body": "Finished #8990", "state": "delivered",
                  "delivered_at": "2026-11-22T13:42:00-06:00"}
        reply = {**status, "id": 9003, "body": "Working on #9001"}
        older = {**request, "id": 8999, "delivered_at": "2026-11-22T06:10:00-06:00"}
        line = ["folders: REQUEST #9001 NOT TAKEN UP, delivered 2026-11-22 07:25, no ledger row, no lead, no reply"]
        cases = (
            ("replay", [request, status], "absent", None, False, line),
            ("broadcast", [{**request, "recipient": "all"}, status], "absent", None, False, []),
            ("reply", [request, status, reply], "absent", None, False, []),
            ("work exists", [request, status], "absent", None, True, []),
            ("working", [request, status], "working", now - 3600, False, []),
            ("recent delivery", [{**request, "delivered_at": "2026-11-22T14:20:00-06:00"}],
             "absent", None, False, []),
            ("over 24 hours", [{**request, "delivered_at": "2026-11-21T14:29:00-06:00"}],
             "absent", None, False, []),
            ("oldest", [request, status, older], "absent", None, False,
             ["folders: REQUEST #8999 NOT TAKEN UP, delivered 2026-11-22 06:10, no ledger row, no lead, no reply"]),
            ("idle", [request, status], "idle", now - 1200, False, line),
        )
        for name, rows, state, since, has_work, expected in cases:
            with self.subTest(case=name):
                self.assertEqual(unanswered_requests("folders", ("folders", "Coord-folders", "agent-folders"),
                                                     rows, state, since, has_work, now, 20), expected)
