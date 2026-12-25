# codechi:test rit
"""Wall deadlines and the ordering of the actual prompt and its state stamps."""
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.mailstore import FakeMailStore
from dan.fakes.panes import FakePanes
from dan.scheduler.plan import plan
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat
from dan.testing.scheduler_team import FakeTeam

from loop_support import make_runtime, starts_turns


def decisions(clock, rec, pending=()):
    return plan([("a", "lane")], {"a": "idle"}, {"a": pending}, {"a": rec},
                clock.now(), 16, 20, 2, idle_exit_min=60)


def test_gather_then_clear_and_idle_boundary():
    clock = FakeClock(10000)
    mail = [(1, 9900, "NOTE", True), (2, 10000, "REQUEST"), (3, 10001, "RUNTIME")]
    rec = {"state_since": 7000}
    clock.sleep(29.999)
    assert decisions(clock, rec, mail) == []
    clock.sleep(.001)
    assert decisions(clock, rec, mail) == [("deliver", "a", (2, 1))]
    assert decisions(clock, rec, mail[2:]) == [("deliver", "a", (3,))]
    clock.sleep(570)
    assert decisions(clock, dict(rec, idle_clear={"at": 10030})) == []
    assert decisions(clock, rec) == [("stop", "a", "idle")]


@pytest.mark.parametrize("compact,seconds", [(False, 50), (True, 600)])
def test_turn_retry_boundary(compact, seconds):
    clock = FakeClock(10000)
    rec = dict(delivered_at=clock.now(), awaiting_turn=True, last_mids=[3], compacting=compact)
    clock.sleep(seconds - .001)
    assert decisions(clock, rec) == []
    clock.sleep(.001)
    assert decisions(clock, rec) == [("redeliver", "a", (3,))]


@pytest.fixture
def seat():
    clock = FakeClock(10000)
    panes = FakePanes(clock)
    pane = panes.workspace_create("/", "test")["root_pane"]["pane_id"]
    panes.attach_agent(pane, "a", pid=1, birth="one")
    team = FakeTeam(loop.root, ["a"])
    rt = make_runtime(team, clock=clock, log=lambda _: None, herdr=panes, store=FakeMailStore(clock))
    rt.screen_hold = lambda *args, **kwargs: None
    return clock, rt, team.session("a")


def test_stop_retry_uses_exact_doubling_deadlines(seat):
    clock, rt, s = seat
    st = {"a": {"identity": {"pid": 1, "birth": "earlier"}}}
    rt.terminals.run(s.agent, "/", ["bash"], labels={"dan.team": rt.team.product, "dan.seat": s.agent})
    sent = starts_turns(rt.terminals)
    for delay in (30, 60, 120, 240, 480, 600, 600):
        assert rt.stop(s, st, "idle") is False
        due = clock.now() + delay
        assert st["a"]["stop_retry_at"] == due
        clock.sleep(delay - .001)
        assert rt.stop(s, st, "idle") is False
        assert st["a"]["stop_retry_at"] == due
        clock.sleep(.001)
    assert sent == rt.herdr.keys == []


def test_clear_then_resume_stamps_follow_prompt(seat):
    clock, rt, s = seat
    address = put_seat(rt, s, "a")
    st = rt.team.load_state()
    sent = []

    def on_input(address, text):
        sent.append((address, text))
        clock.sleep(3)
        rt.terminals.report(address, "working")

    rt.terminals._input = on_input
    cleared = []
    for cmd in ("/clear", "/seat-resume a"):
        rt.terminals.report(address, "idle")
        mid = rt.store.add("runtime", "codeteam", "RUNTIME", s.display, "a", cmd)
        rt.deliver(s, mid, st)
        assert st["a"]["delivered_at"] == clock.now()
        assert st["a"]["last_mids"] == [mid]
        assert rt.store.get(mid)["state"] == "delivered"
        cleared = cleared or [clock.now()]
        assert st["a"]["cleared_at"] == cleared[0] >= 10003
        clock.sleep(50)
    assert sent == [(address, "/clear\r"), (address, "/seat-resume a\r")]


def test_lock_excludes_second_loop_and_heartbeat_follows_tick(tmp_path):
    rt = make_runtime(SimpleNamespace(dir=tmp_path, poll_s=5), log=lambda _: None)
    path = tmp_path / "heartbeat"
    observations = []

    def tick():
        observations.append(rt.loop_alive())
        rt.clock.sleep(2.75)
        return [], {}

    rt.tick = tick
    assert not rt.loop_alive()
    token = rt.files.lock(tmp_path / "run.lock", timeout=0)
    try:
        with pytest.raises(SystemExit, match="another loop is already running for this team"):
            rt.run(once=True)
        assert observations == [] and not rt.files.exists(path)
    finally:
        rt.files.unlock(token)
    rt.run(once=True)
    assert observations == [True] and not rt.loop_alive()
    assert rt.files.read_bytes(path) == b"1800000002"
    assert not rt.files.exists(tmp_path / "heartbeat.tmp")
    rt.tick = lambda: 1 / 0
    rt.clock.sleep(5)
    rt.run(once=True)
    assert rt.files.read_bytes(path) == b"1800000002"
    assert not rt.loop_alive()


def test_inbox_moves_only_valid_records_once_in_order(tmp_path):
    from dan.model.mail import FLAG_NO_WAKE

    team = FakeTeam(tmp_path, ["a"])
    rt = make_runtime(team, log=lambda _: None)
    box = team.ports.seats.inbox("a")
    rt.files.ensure_folder(box)
    records = {"03.json": '{"from":"Orc-Fake","to":"all","text":"later"}',
               "02.json": "incomplete", "01.json": '{"from":"lane","to":"all","text":"first"}'}
    for name, text in records.items():
        rt.files.write_text(box / name, text)
    rt.ingest_v1_inboxes()
    rt.ingest_v1_inboxes()
    assert [(r["body"], r["state"], r["flags"]) for r in rt.store.recent()] == [
        ("first", "delivered", 0), ("later", "queued", FLAG_NO_WAKE)]
    assert rt.files.glob(box, "*.json") == [box / "02.json"]
    for name in ("01.json", "03.json"):
        assert rt.files.read_text(box / "read" / name) == records[name]


def test_turn_record_lock_and_private_publication(tmp_path, monkeypatch):
    from dan.scheduler.record_model_turn import record_model_turn

    rt = make_runtime(SimpleNamespace())
    path = tmp_path / "turns.json"
    lock = tmp_path / "turns.json.lock"
    write = rt.files.write_atomic
    held = []

    def observe(*args, **kwargs):
        held.append(rt.files.lock(lock, timeout=0))
        write(*args, **kwargs)

    monkeypatch.setattr(rt.files, "write_atomic", observe)
    record_model_turn(rt.files, "opus", 150, path)
    assert held == [None]
    assert rt.files.info(path).mode == 0o600
    assert rt.files.read_bytes(path) == b'{"opus": 150.0}'
    token = rt.files.lock(lock, timeout=0)
    assert token is not None
    rt.files.unlock(token)
