# codechi:test rit
import io
import json
import sys

import pytest

import codeteam2.program as program
from codeteam2.cli import main


@pytest.mark.parametrize(
    "installed_first, expected",
    [
        pytest.param(False, "files", id="installed-after-first-pick"),
        pytest.param(True, "moot", id="removed-after-first-pick"),
    ],
)
def test_team_memory_first_pick(memory_program, memory_net, monkeypatch, capsys, installed_first, expected):
    monkeypatch.setenv("CODETEAM_TEAM", "e2eteam")
    manifest, backend = memory_program.manifest, memory_program.backend
    plugin = memory_program.home / ".claude/plugins/installed_plugins.json"
    assert not backend.exists()
    if installed_first:
        plugin.parent.mkdir(parents=True)
        plugin.write_text(json.dumps({"plugins": {"mootx01@x": []}}))

    program.loop_session.cache_clear()
    if installed_first:
        with pytest.raises(SystemExit, match="codeteam2 handoff: network disabled"):
            main(["handoff", str(manifest)])
        assert len(memory_net) == 1
    else:
        main(["handoff", str(manifest)])
        assert not memory_net
    assert backend.read_text().strip() == expected

    if installed_first:
        plugin.unlink()
    else:
        plugin.parent.mkdir(parents=True)
        plugin.write_text(json.dumps({"plugins": {"mootx01@x": []}}))
    memory_net.clear()
    monkeypatch.setattr(sys, "stdin", io.StringIO("second handoff body\n"))
    program.loop_session.cache_clear()
    if installed_first:
        with pytest.raises(SystemExit, match="codeteam2 handoff: network disabled"):
            main(["handoff", str(manifest)])
        assert len(memory_net) == 1
    else:
        main(["handoff", str(manifest)])
        program.loop_session.cache_clear()
        main(["handoff", str(manifest), "--read"])
        assert capsys.readouterr().out.strip() == "second handoff body"
        assert not memory_net
    assert backend.read_text().strip() == expected
