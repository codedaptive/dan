# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.model.errors import TerminalError
from dan.team.constants import CODETEAM2

from loop_support import RecordingTerminals, make_runtime


@pytest.mark.parametrize("case", ["no-terminal", "stale", "fresh", "finished"])
def test_ensure_loop(tmp_path, case):
    team = SimpleNamespace(dir=tmp_path, poll_s=2, product="example", manifest=tmp_path / "team.toml",
                           data=SimpleNamespace(root=tmp_path / "root"))
    rt = make_runtime(team, terminals=RecordingTerminals() if case == "finished" else None)
    old = []
    if case != "no-terminal":
        old.append(rt.terminals.run("loop", "/old", ["old"], labels={"dan.team": "example", "dan.seat": "loop"}))
        if case == "stale":
            old.append(rt.terminals.run("loop-old", "/old", ["old"], labels={"dan.team": "example", "dan.seat": "loop"}))
        if case == "finished":
            rt.terminals.kill(old[0].address)
            rt.terminals.operations.clear()
        rt.files.write_text(team.dir / "heartbeat", str(int(rt.clock.now()) - (30 if case == "fresh" else 61)))
    before = rt.terminals.list()
    result = rt.ensure_loop()
    if case == "fresh":
        assert result is None
        assert rt.terminals.list() == before
        return
    if case == "finished":
        assert rt.terminals.operations == [("rm", old[0].address)]
    for term in old:
        with pytest.raises(TerminalError) as error:
            rt.terminals.get(term.address)
        assert error.value.kind == "not_found"
    assert rt.terminals.list() == [result]
    assert result.state == "live"
    assert result.name == "loop"
    assert result.cwd == str(tmp_path / "root")
    assert result.argv == (str(CODETEAM2), "run", str(tmp_path / "team.toml"))
    assert result.labels == {"dan.team": "example", "dan.seat": "loop", "herdr.space": "example",
                             "herdr.tab": "example.Team"}
