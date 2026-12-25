# codechi:test zit
import pytest

from dan.testing.scheduler_put_seat import put_seat


@pytest.mark.parametrize(
    ("status", "record", "expected"),
    [
        pytest.param("blocked", {}, ["extract"], id="blocked"),
        pytest.param("idle", {"view": "request-lead"}, ["extract"], id="idle-view"),
        pytest.param("idle", {"prompt_since": 1_799_999_999}, [], id="idle-prompt"),
        pytest.param("working", {"stopping_at": 1_799_999_999, "exit_confirmed": False}, [], id="working-stop"),
        pytest.param("idle", {"draft_since": 1_799_999_999}, [], id="idle-draft"),
        pytest.param(None, {"view": "request-lead"}, [], id="absent"),
    ],
)
def test_tick_screen_pass(exit_dialog_setup, monkeypatch, status, record, expected):
    rt, seat = exit_dialog_setup.rt, exit_dialog_setup.session
    if status is not None:
        address = put_seat(rt, seat, "extract")
        rt.terminals.report(address, status)
    rt.team.update_state(seat.key, record)
    calls = []
    screen_hold = rt.screen_hold

    def record_screen(session, *args, **kwargs):
        calls.append(session.key)
        return screen_hold(session, *args, **kwargs)

    monkeypatch.setattr(rt, "screen_hold", record_screen)
    rt.tick()
    assert calls == expected


def test_tick_clears_permission_prompt_on_blocked_to_idle(exit_dialog_setup):
    rt, seat = exit_dialog_setup.rt, exit_dialog_setup.session
    address = put_seat(rt, seat, "extract")
    rt.terminals.report(address, "blocked", "permission")
    rt.tick()
    rt.team.update_state(seat.key, {"prompt_since": 1_799_999_999, "prompt_first_seen": 1_799_999_800,
                                    "prompt_pending": True})
    rt.terminals.report(address, "idle")
    rt.tick()
    rec = rt.team.load_state()[seat.key]
    assert rec["prompt_since"] is None
    assert rec["prompt_first_seen"] is None
    assert rec["prompt_pending"] is None
