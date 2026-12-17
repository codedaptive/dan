# codechi:test rit
import pytest

from dan.deck.collect.landing_summary import landing_summary


@pytest.mark.parametrize(("entries", "reviews", "landed", "published", "running", "want"), [
    pytest.param([], {}, [], [], set(),
                 {"review_waiting": 0, "review_oldest_s": None, "held": 0, "promoted_age_s": None},
                 id="none-waiting"),
    pytest.param(
        [{"wos": 42, "review": "pending", "hold": True}, {"wos": ["a"], "review": "pending"}],
        {"a": {"reviewers": "Kong", "requested": "2023-11-14T15:13:20-06:00"}},
        [], [], set(),
        {"review_waiting": 0, "review_oldest_s": None, "held": 0, "promoted_age_s": None},
        id="damaged-entry-and-reviewers"),
    pytest.param(
        [{"wos": ["a"], "review": "pending"}, {"wos": ["b"], "review": "pending"},
         {"wos": ["c"], "review": "land"}],
        {"a": {"reviewers": {"Kong": "pending"}, "requested": "2023-11-14T15:13:20-06:00"},
         "b": {"reviewers": {"Kong": "pending"}, "requested": "2023-11-14T14:13:20-06:00"},
         "c": {"reviewers": {"Kong": "pending"}, "requested": "2023-11-14T13:13:20-06:00"}},
        [{"time": "2023-11-14T16:03:20-06:00", "promote": "abc", "to": "main"}],
        [{"time": "2023-11-14T16:08:20-06:00", "commit": "def"}], set(),
        {"review_waiting": 2, "review_oldest_s": 7200.0, "held": 0, "promoted_age_s": 300.0},
        id="oldest-wait-and-newest-publish"),
    pytest.param(
        [{"wos": ["a"], "review": "pending", "hold": True}],
        {"a": {"reviewers": {"Kong": "pending"}, "requested": "2023-11-14T15:13:20-06:00"}},
        [], [], set(),
        {"review_waiting": 0, "review_oldest_s": None, "held": 1, "promoted_age_s": None}, id="old-hold"),
    pytest.param(
        [{"wos": ["a"], "review": "pending", "hold": {"by": "Kong", "at": "2023-11-14T15:13:20-06:00",
                                                        "because": "review"}}],
        {"a": {"reviewers": {"Kong": "pending"}, "requested": "2023-11-14T15:13:20-06:00"}},
        [], [], set(),
        {"review_waiting": 0, "review_oldest_s": None, "held": 1, "promoted_age_s": None}, id="new-hold"),
    pytest.param([], {}, [{"time": "2023-11-14T16:08:20-06:00", "to": "main"}], [], set(),
                 {"review_waiting": 0, "review_oldest_s": None, "held": 0, "promoted_age_s": None},
                 id="no-promote"),
    pytest.param(
        [{"wos": ["a"], "review": "pending"}],
        {"a": {"reviewers": {"Kong": "pending"}, "requested": "2023-11-14T15:13:20-06:00"}},
        [], [], {"a"},
        {"review_waiting": 0, "review_oldest_s": None, "held": 0, "promoted_age_s": None}, id="running"),
])
def test_landing_summary(entries, reviews, landed, published, running, want):
    assert landing_summary(entries, reviews, landed, published, running, 1_700_000_000) == want
