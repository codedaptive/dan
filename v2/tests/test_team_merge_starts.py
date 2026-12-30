# codechi:test zut
"""codeteam v2 unit tests: team.merge_starts."""
import unittest

import pytest


@pytest.mark.parametrize("st,disk,expected", [
    pytest.param({"a": {"starting_at": 100, "agents_checked": 100, "agents_resumed": 100, "agents_resume": True,
                        "agents_missing": ["x"], "agents_resumes": 1}},
                 {"a": {"starting_at": 200, "agents_checked": 200, "agents_resumed": None, "agents_resume": False,
                        "agents_missing": None, "agents_resumes": 2}},
                 {"starting_at": 200, "agents_checked": 200, "agents_resumed": None, "agents_resume": False,
                  "agents_missing": None, "agents_resumes": 2}, id="agent-check-state"),
    pytest.param({"a": {"starting_at": 100, "sid": "old", "earlier_sids": []}},
                 {"a": {"starting_at": 200, "sid": "new", "earlier_sids": [
                     {"sid": "old", "ended_at": 200.0}]}},
                 {"starting_at": 200, "sid": "new", "earlier_sids": [{"sid": "old", "ended_at": 200.0}]},
                 id="earlier-sids"),
    pytest.param({"a": {"starting_at": 100, "slash_sent": False}},
                 {"a": {"starting_at": 200, "slash_sent": True}},
                 {"starting_at": 200, "slash_sent": True}, id="slash-sent"),
    pytest.param({"a": {"starting_at": 100, "ended_at": 150.0, "exit_code": None, "end_reason": "lost"}},
                 {"a": {"starting_at": 200, "ended_at": None, "exit_code": None, "end_reason": None}},
                 {"starting_at": 200, "ended_at": None, "exit_code": None, "end_reason": None}, id="end-reason"),
    pytest.param({"a": {"starting_at": 100, "start_id": "old", "recovery_failed": "api_error"}},
                 {"a": {"starting_at": 200, "start_id": "new"}},
                 {"starting_at": 200, "start_id": "new"}, id="new-start-clears-old-failure"),
    pytest.param({"a": {"starting_at": 100, "start_id": "old"}},
                 {"a": {"starting_at": 200, "start_id": "new", "recovery_failed": "api_error"}},
                 {"starting_at": 200, "start_id": "new", "recovery_failed": "api_error"},
                 id="new-start-preserves-new-failure"),
    pytest.param({"a": {"starting_at": 100, "start_id": "same", "recovery_failed": "api_error"}},
                 {"a": {"starting_at": 200, "start_id": "same"}},
                 {"starting_at": 200, "start_id": "same", "recovery_failed": "api_error"},
                 id="same-start-preserves-failure"),
])
def test_a_newer_disk_start_carries_its_fields(st, disk, expected):
    from dan.team.merge_state import merge_starts

    assert merge_starts(st, disk) == ["a"]
    assert st["a"] == expected


class MergeStartsTests(unittest.TestCase):
    def test_an_older_disk_start_leaves_the_agent_check_state(self):
        from dan.team.merge_state import merge_starts
        st = {"a": {"starting_at": 200, "agents_checked": 200, "agents_resume": False}}
        merge_starts(st, {"a": {"starting_at": 100, "agents_checked": 100, "agents_resume": True}})
        self.assertEqual(st["a"], {"starting_at": 200, "agents_checked": 200, "agents_resume": False})
