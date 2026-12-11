"""The restart request is recorded in real team state without sending mail."""
import re

import pytest

from conftest import FakeHerdr, integration_module
from codeteam2 import cli
from codeteam2.scheduler import Runtime

pytestmark = integration_module


@pytest.mark.parametrize("names, marked, unknown", [
    pytest.param(["core"], {"core"}, None, id="key"),
    pytest.param(["Coord-core"], {"core"}, None, id="display"),
    pytest.param(["demo-core"], {"core"}, None, id="agent"),
    pytest.param(["Designer-Demo"], {"Designer-Demo"}, None, id="explicit-designer"),
    pytest.param(["all"], {"orc", "core"}, None, id="all-skips-designer"),
    pytest.param(["all", "Designer-Demo"], {"orc", "core", "Designer-Demo"}, None, id="all-and-designer"),
    pytest.param(["core", "missing-session"], set(), "missing-session", id="unknown-atomic"),
])
def test_restart_when_safe(patrol_case, monkeypatch, capsys, names, marked, unknown):
    build, _, store, _ = patrol_case
    team = build(False)
    herdr = FakeHerdr({})
    monkeypatch.setattr(cli, "Runtime", lambda team, log: Runtime(team, log=log, herdr=herdr, store=store))
    store.add("general", "Orc", "NOTE", "Coord-core", "core", "existing")
    before = store.db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    argv = ["restart-when-safe", team.manifest, *names]

    if unknown:
        with pytest.raises(SystemExit) as error:
            cli.main(argv)
        output = capsys.readouterr()
        assert error.value.code not in (None, 0)
        assert unknown in str(error.value.code) + output.err + output.out
    else:
        cli.main(argv)
        output = capsys.readouterr().out
        first = team.load_state()
        cli.main(argv)
        repeated = capsys.readouterr().out
        if "all" in names:
            timestamp = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} "
            output = re.sub(timestamp, "", output, flags=re.MULTILINE)
            repeated = re.sub(timestamp, "", repeated, flags=re.MULTILINE)
            path = team.dir / "codeteam2.log"
            log = path.read_text().splitlines() if path.exists() else []
            if names == ["all"]:
                assert any("Designer-Demo" in line for line in log)
            else:
                assert not any("Designer-Demo" in line and "skipped" in line for line in log)
        assert repeated == output
        assert team.load_state() == first

    state = team.load_state()
    assert {key for key, record in state.items() if record.get("restart_pending")} == marked
    assert store.db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == before
