"""initial_agents (work order start-agent-check): the agent list a session started with, from its transcript's last
initial agent_listing_delta at or after the start and the deltas after it. Unit tests: the pure function over
in-memory records shaped like a real transcript's (Model-Extractor, 2026-11-19, the isInitial line)."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.initial_agents import initial_agents  # noqa: E402

UTC = dt.timezone.utc
START = dt.datetime(2026, 11, 19, 19, 42, 0, tzinfo=UTC).timestamp()
LISTED = ["change-reviewer", "port-coder-3", "root-cause-investigator", "spec-guard-check", "test-runner"]


def listing(stamp, added, removed=(), initial=False):
    att = {"type": "agent_listing_delta", "addedTypes": list(added), "builtInTypes": [],
           "builtInPluginTypes": [], "removedTypes": list(removed), "showConcurrencyNote": True}
    if initial:
        att["isInitial"] = True
    return {"type": "attachment", "timestamp": stamp, "isSidechain": False, "attachment": att}


def other(stamp, kind):
    return {"type": "attachment", "timestamp": stamp, "attachment": {"type": kind, "isInitial": True,
                                                                     "addedTypes": ["not-an-agent"]}}


def user(stamp):
    return {"type": "user", "timestamp": stamp, "message": {"role": "user", "content": "hello"}}


class InitialAgentsTests(unittest.TestCase):
    def test_the_real_initial_listing(self):
        records = [user("2026-11-19T19:42:04.100Z"), other("2026-11-19T19:42:05.800Z", "skill_listing"),
                   other("2026-11-19T19:42:05.850Z", "deferred_tools_delta"),
                   listing("2026-11-19T19:42:05.892Z", LISTED, initial=True)]
        self.assertEqual(initial_agents(records, START), {"change-reviewer", "port-coder-3",
                                                         "root-cause-investigator", "spec-guard-check",
                                                         "test-runner"})

    def test_no_initial_listing_is_none(self):
        self.assertIsNone(initial_agents([], START))
        self.assertIsNone(initial_agents([user("2026-11-19T19:42:04Z")], START))

    def test_a_skill_listing_is_not_an_agent_listing(self):
        self.assertIsNone(initial_agents([other("2026-11-19T19:42:05Z", "skill_listing")], START))

    def test_a_delta_without_an_initial_listing_is_none(self):
        self.assertIsNone(initial_agents([listing("2026-11-19T19:42:06Z", ["a"])], START))

    def test_a_listing_before_the_start_does_not_count(self):
        self.assertIsNone(initial_agents([listing("2026-11-19T19:41:59.999Z", LISTED, initial=True)], START))

    def test_a_listing_at_the_start_counts(self):
        self.assertEqual(initial_agents([listing("2026-11-19T19:42:00Z", ["a", "b"], initial=True)], START),
                         {"a", "b"})

    def test_records_without_a_readable_timestamp_are_skipped(self):
        bare = listing("x", ["a"], initial=True)
        del bare["timestamp"]
        self.assertIsNone(initial_agents([bare, listing("not a time", ["b"], initial=True)], START))
        # a skipped record does not stop the next one counting
        self.assertEqual(initial_agents([bare, listing("2026-11-19T19:42:05Z", ["c"], initial=True)], START), {"c"})

    def test_later_deltas_add_and_remove(self):
        records = [listing("2026-11-19T19:42:05Z", ["a", "b"], initial=True),
                   listing("2026-11-19T19:43:00Z", ["c"]),
                   listing("2026-11-19T19:44:00Z", ["d"], removed=["a"]),
                   other("2026-11-19T19:44:30Z", "skill_listing")]
        self.assertEqual(initial_agents(records, START), {"b", "c", "d"})

    def test_the_last_initial_listing_starts_over(self):
        # A compaction or a resume writes a new initial listing in the same file: only it and what follows count.
        records = [listing("2026-11-19T19:42:05Z", ["a", "b", "c"], initial=True),
                   listing("2026-11-19T19:43:00Z", ["d"]),
                   listing("2026-11-19T19:50:00Z", ["b"], initial=True),
                   listing("2026-11-19T19:51:00Z", ["e"])]
        self.assertEqual(initial_agents(records, START), {"b", "e"})

    def test_an_earlier_start_s_listing_is_ignored_after_a_resume(self):
        resumed_at = dt.datetime(2026, 11, 19, 20, 0, 0, tzinfo=UTC).timestamp()
        records = [listing("2026-11-19T19:42:05Z", ["a", "b", "c"], initial=True)]
        self.assertIsNone(initial_agents(records, resumed_at))
        records.append(listing("2026-11-19T20:00:04Z", ["a"], initial=True))
        self.assertEqual(initial_agents(records, resumed_at), {"a"})


if __name__ == "__main__":
    unittest.main()
