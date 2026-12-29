# codechi:test zit
from types import SimpleNamespace

import pytest

from dan.fakes.team_memory import FakeTeamMemory
from dan.model.handoff import Handoff
from dan.runtime.init.carry_team_handoffs import carry_team_handoffs


@pytest.mark.parametrize("reason", [None, "denied"], ids=["carry", "refusal"])
def test_carry_team_handoffs(runtime_session, shared_files, tmp_path, capsys, reason):
    root = tmp_path / "team-root"
    manifest = tmp_path / "team.toml"
    shared_files.write_text(manifest, f'''
repo = "{root / "design" / "repo-main"}"
worktree_root = "{root}"
base = "main"
[[assistants]]
name = "helper"
tier = "design"
''')
    t = runtime_session.Team(manifest)
    memory = FakeTeamMemory()
    runtime_session.ports.open_team = {t.manifest: SimpleNamespace(memory=memory)}.__getitem__
    calls = []

    def handoff_readable(manifest, seat):
        calls.append((manifest, seat))
        return reason if seat == "app" else None

    orc = root / "design" / "Orchestrator" / "ledger" / "reports" / "handoff.md"
    app = root / "workcrews" / "app" / "ledger" / "reports" / "handoff.md"
    for path, text in ((orc, "Orc handoff\n"), (app, "App handoff\n")):
        shared_files.ensure_folder(path.parent)
        shared_files.write_text(path, text)

    if reason:
        with pytest.raises(SystemExit, match="handoff not readable: app: denied"):
            carry_team_handoffs(runtime_session, t, ["app"], handoff_readable)
        assert (t.manifest, "app") in calls
        assert memory.handoff("orc") is None
        assert memory.handoff("app") is None
        return

    carry_team_handoffs(runtime_session, t, ["app"], handoff_readable)

    assert (t.manifest, "app") in calls
    assert memory.handoff("orc") == Handoff("orc", "1970-01-01T00:00:00Z", "Orc handoff\n")
    assert memory.handoff("app") == Handoff("app", "1970-01-01T00:00:00Z", "App handoff\n")
    assert memory.handoff("helper") is None
    assert [line.strip() for line in capsys.readouterr().out.splitlines()] == [
        f"handoff carried: orc: {orc}",
        f"handoff carried: app: {app}",
    ]
