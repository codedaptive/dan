"""Fresh deliveries are cleared, isolated, and respect ordinary delivery guards."""
import pytest

from test_v2 import NOW, P
from codeteam2.scheduler import bundle
from codeteam2.store import RUNTIME


def item(mid, kind="NOTE", ride=False, fresh=False):
    return (mid, NOW - 60, kind, ride, fresh)


def actions(items, **kwargs):
    return P(sessions=[("a", "lane")], status={"a": "idle"}, pending={"a": items}, **kwargs)


def test_fresh_head_requires_clear_without_gather_delay():
    assert actions([item(7, fresh=True)], gather_s=300, st={"a": {"state_since": NOW - 600}}) == [("clear", "a", 7)]


def test_cleared_fresh_goes_alone_with_mail_and_ride_behind():
    assert actions([item(7, fresh=True), item(8), item(9, ride=True)],
                   st={"a": {"cleared_for": 7}}) == [("deliver", "a", (7,))]


@pytest.mark.parametrize("status,extra", [
    ("working", {"between_turns": {"a"}}),
    ("idle", {"st": {"a": {"bg_until": NOW + 60}}}),
    ("unknown", {}),
])
def test_fresh_waits_until_quiet(status, extra):
    assert P(sessions=[("a", "lane")], status={"a": status}, pending={"a": [item(7, fresh=True)]}, **extra) == []


def test_real_mail_bundle_stops_before_fresh():
    assert actions([item(1), item(2, fresh=True), item(3)]) == [("deliver", "a", (1,))]


def test_ride_before_fresh_cannot_bypass_clear():
    assert actions([item(1, ride=True), item(2, fresh=True), item(3)]) == [("clear", "a", 2)]


def test_ride_before_cleared_fresh_waits():
    assert actions([item(1, ride=True), item(2, fresh=True), item(3)],
                   st={"a": {"cleared_for": 2}}) == [("deliver", "a", (2,))]


def test_ride_fresh_runtime_never_hands_out_uncleared_fresh():
    assert actions([item(1, ride=True), item(2, fresh=True), item(3, RUNTIME)]) == [("clear", "a", 2)]


def test_due_agent_check_prevents_clear():
    assert actions([item(7, fresh=True)], agents_due={"a"}) == []


def test_different_fresh_requires_its_own_clear():
    assert actions([item(8, fresh=True)], st={"a": {"cleared_for": 7}}) == [("clear", "a", 8)]


def test_no_fresh_preserves_gather_warm_ride_runtime_and_cap():
    assert actions([item(1)], gather_s=90, st={"a": {"state_since": NOW - 600}}) == []
    assert actions([item(1)], gather_s=90, st={"a": {"state_since": NOW - 1}}) == [("deliver", "a", (1,))]
    assert actions([item(1, ride=True), item(2)]) == [("deliver", "a", (2, 1))]
    assert actions([item(1, ride=True), item(2, RUNTIME), item(3)]) == [("deliver", "a", (2,))]
    assert bundle([item(i) for i in range(1, 31)], NOW, 0) == (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)


def test_fresh_ride_along_before_runtime_is_cleared_not_handed_out():
    assert actions([item(1, ride=True, fresh=True), item(2, RUNTIME)]) == [("clear", "a", 1)]
    assert bundle([item(1, ride=True, fresh=True), item(2, RUNTIME)], NOW, 0) == ()


def test_fresh_put_back_by_redeliver_goes_again_without_second_clear(tmp_path):
    from codeteam2.scheduler import Runtime
    from test_v2 import FakeHerdr, FakeStore, FakeTeam
    team, store = FakeTeam(tmp_path, ["a"]), FakeStore()
    rt = Runtime(team, log=lambda *_: None, herdr=FakeHerdr({"a": "idle"}), store=store)
    s = team.sessions()[0]
    mid = store.add("general", "codeteam", "REQUEST", "a", "a", "marked", fresh=True)
    st = {"a": {"cleared_for": mid}}
    rt.deliver(s, (mid,), st)
    rt.redeliver(s, (mid,), st)
    assert store.get(mid)["state"] == "queued"
    assert actions([item(mid, fresh=True)], st=st) == [("deliver", "a", (mid,))]
