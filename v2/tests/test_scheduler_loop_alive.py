# codechi:test zut
from types import SimpleNamespace

import pytest
from loop_support import RecordingTerminals, make_runtime


@pytest.mark.parametrize(
    "terminal,age,poll_s,expected",
    [
        pytest.param("none", 0, 2, False, id="no-terminal"),
        pytest.param("live", 30, 2, True, id="fresh-floor"),
        pytest.param("live", 61, 2, False, id="stale-floor"),
        pytest.param("live", None, 2, False, id="no-heartbeat"),
        pytest.param("live", 80, 30, True, id="fresh-three-polls"),
        pytest.param("live", 95, 30, False, id="stale-three-polls"),
        pytest.param("other", 0, 2, False, id="other-team"),
        pytest.param("killed", 0, 2, False, id="killed-terminal"),
    ],
)
def test_loop_alive(tmp_path, terminal, age, poll_s, expected):
    team = SimpleNamespace(dir=tmp_path, poll_s=poll_s, product="example")
    rt = make_runtime(team, terminals=RecordingTerminals() if terminal == "killed" else None)
    if terminal != "none":
        labels = {"dan.team": "other" if terminal == "other" else "example", "dan.seat": "loop"}
        term = rt.terminals.run("loop", "/work", ["run"], labels=labels)
        if terminal == "killed":
            rt.terminals.kill(term.address)
    if age is not None:
        rt.files.write_text(team.dir / "heartbeat", str(int(rt.clock.now()) - age))
    token = rt.files.lock(team.dir / "run.lock", timeout=0) if terminal == "none" else None
    try:
        assert rt.loop_alive() is expected
    finally:
        if token is not None:
            rt.files.unlock(token)

