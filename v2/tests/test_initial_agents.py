"""initial_agents: replay a transcript's agent listings, including deltas written after a resume.
A resumed session writes no first listing, only change lines (none when its list is unchanged), to the same
transcript. Unit tests use in-memory transcript records."""
import datetime as dt
import sys
import pytest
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


BARE = listing("x", ["a"], initial=True)
del BARE["timestamp"]
RESUMED_AT = dt.datetime(2026, 11, 19, 20, 0, 0, tzinfo=UTC).timestamp()


@pytest.mark.parametrize("records, since, expected", [
    pytest.param([user("2026-11-19T19:42:04.100Z"), other("2026-11-19T19:42:05.800Z", "skill_listing"),
                  other("2026-11-19T19:42:05.850Z", "deferred_tools_delta"),
                  listing("2026-11-19T19:42:05.892Z", LISTED, initial=True)], START,
                 {"change-reviewer", "port-coder-3", "root-cause-investigator", "spec-guard-check", "test-runner"},
                 id="real-listing"),
    pytest.param([], START, None, id="empty"),
    pytest.param([user("2026-11-19T19:42:04Z")], START, None, id="user-only"),
    pytest.param([other("2026-11-19T19:42:05Z", "skill_listing")], START, None, id="skill-only"),
    pytest.param([listing("2026-11-19T19:42:06Z", ["a"])], START, None, id="delta-only"),
    pytest.param([listing("2026-11-19T19:41:59.999Z", LISTED, initial=True)], START, None, id="before-start"),
    pytest.param([listing("2026-11-19T19:42:00Z", ["a", "b"], initial=True)], START, {"a", "b"}, id="at-start"),
    pytest.param([BARE, listing("not a time", ["b"], initial=True)], START, None, id="invalid-timestamps"),
    pytest.param([BARE, listing("2026-11-19T19:42:05Z", ["c"], initial=True)], START, {"c"}, id="skip-then-list"),
    pytest.param([listing("2026-11-19T19:42:05Z", ["a", "b"], initial=True),
                  listing("2026-11-19T19:43:00Z", ["c"]),
                  listing("2026-11-19T19:44:00Z", ["d"], removed=["a"]),
                  other("2026-11-19T19:44:30Z", "skill_listing")], START, {"b", "c", "d"}, id="deltas"),
    pytest.param([listing("2026-11-19T19:42:05Z", ["a", "b", "c"], initial=True),
                  listing("2026-11-19T19:43:00Z", ["d"]),
                  listing("2026-11-19T19:50:00Z", ["b"], initial=True),
                  listing("2026-11-19T19:51:00Z", ["e"])], START, {"b", "e"}, id="last-initial"),
    pytest.param([listing("2026-11-19T19:42:05Z", ["a", "b", "c"], initial=True)], RESUMED_AT, None,
                 id="resume-before-listing"),
    # An initial listing written after the resume (a resume writes no first listing) resets the list.
    pytest.param([listing("2026-11-19T19:42:05Z", ["a", "b", "c"], initial=True),
                  listing("2026-11-19T20:00:04Z", ["a"], initial=True)], RESUMED_AT, {"a"}, id="resume-listed"),
    pytest.param([listing("2026-11-19T19:42:05Z", ["change-reviewer", "mechanical-coder-1", "mechanical-coder-2",
                                                  "port-coder-2", "port-coder-3", "preflight-checker", "request-lead",
                                                  "root-cause-investigator", "spec-guard-check", "test-runner"], initial=True),
                  listing("2026-11-19T20:00:04Z", [], removed=["mechanical-coder-1", "mechanical-coder-2",
                          "port-coder-2", "preflight-checker", "request-lead"])], RESUMED_AT,
                 {"change-reviewer", "port-coder-3", "root-cause-investigator", "spec-guard-check", "test-runner"},
                 id="resume-delta"),
    pytest.param({"records": [listing("2026-11-19T20:00:04Z", ["c"], removed=["a"])],
                  "since": RESUMED_AT, "base": {"a", "b"}}, RESUMED_AT, {"b", "c"}, id="base-delta"),
])
def test_initial_agents(records, since, expected):
    actual = initial_agents(**records) if isinstance(records, dict) else initial_agents(records, since)
    if expected is None:
        assert actual is None
    else:
        assert actual == expected
