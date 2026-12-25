# codechi:test rit
import pytest

from dan.fakes.terminals import FakeTerminals
from dan.testing.scheduler_put_seat import put_seat
from loop_support import SCREEN_MAIN_VIEW, SCREEN_PERMISSION, SCREEN_SUBAGENT_VIEW, SCREEN_TYPED, make_runtime


@pytest.mark.parametrize("case,terminal_screen,herdr_screen,options,hold,key", [
    pytest.param("prompt", SCREEN_PERMISSION, None, {}, "permission prompt", None, id="permission-prompt"),
    pytest.param("task", SCREEN_MAIN_VIEW.replace("  ⏺ main", "❯ ⏺ main"), None,
                 {"esc_ok": True}, "task list", "\x1b", id="focused-task-list"),
    pytest.param("view", SCREEN_SUBAGENT_VIEW, None, {"leave_view": True}, "agent view", "down", id="agent-view"),
    pytest.param("expired", SCREEN_PERMISSION, None, {}, "permission prompt", "2", id="permission-no"),
    pytest.param("ended", SCREEN_PERMISSION, SCREEN_PERMISSION, {}, None, None, id="ended-run"),
    pytest.param("missing", SCREEN_PERMISSION, SCREEN_PERMISSION, {}, None, None, id="missing-run"),
    pytest.param("draft", SCREEN_TYPED, SCREEN_TYPED.replace("please also check the", "another draft"),
                 {}, None, None, id="draft-not-a-hold"),
])
def test_screen_hold_reads_recorded_terminal(exit_dialog_setup, case, terminal_screen, herdr_screen, options, hold, key):
    setup = exit_dialog_setup
    inputs = []
    terminals = FakeTerminals(on_input=lambda address, text: inputs.append((address, text)))
    rt = make_runtime(setup.team, log=setup.logs.append, herdr=setup.herdr, store=setup.store, terminals=terminals)
    setup.herdr.screen = herdr_screen
    address = put_seat(rt, setup.session, "extract")
    terminals.write(address, terminal_screen)
    st = rt.team.load_state()
    rec = st.setdefault(setup.session.key, {})
    if case == "ended":
        rec["ended_at"] = rt.clock.now()
    if case == "missing":
        del rec["address"]
    if case in ("expired", "ended", "missing"):
        rec["prompt_since"] = rt.clock.now() - 200

    assert rt.screen_hold(setup.session, st, **options) == hold
    if case == "prompt":
        assert rec["prompt_since"] == rt.clock.now()
    if case == "draft":
        assert "draft_since" not in rec
    assert inputs == ([(address, key)] if key else [])
    assert setup.herdr.keys == []


def test_stop_holds_for_recorded_terminal_agent_view(exit_dialog_setup):
    setup = exit_dialog_setup
    inputs = []
    terminals = FakeTerminals(on_input=lambda address, text: inputs.append((address, text)))
    rt = make_runtime(setup.team, log=setup.logs.append, herdr=setup.herdr, store=setup.store, terminals=terminals)
    address = put_seat(rt, setup.session, "extract")
    terminals.write(address, SCREEN_SUBAGENT_VIEW)
    st = rt.team.load_state()

    assert rt.stop(setup.session, st, "asked") is False
    assert inputs == []
    assert setup.herdr.keys == []
