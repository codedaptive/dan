from dan.testing import scheduler as loop
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_team import FakeTeam

NOW = 1_800_000_000.0


def idle_scenario(tmp_path, monkeypatch, make_runtime):
    monkeypatch.setattr(loop.clock, "now", lambda: NOW + 60)
    commands = tmp_path / ".claude" / "commands"
    loop.files.ensure_folder(commands)
    for name in ("refocus", "prepare-for-compact", "recover-from-compact", "start-clean", "seat-resume"):
        loop.write(commands / f"{name}.md", "")
    team = FakeTeam(tmp_path, ["a", "other"])
    team.idle_mode = "clear"
    team.cfg = {}
    herdr = FakeHerdr({"a": "idle", "other": "working"})
    herdr.screen = "❯ "
    store = loop.FakeMailStore(loop.clock)
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=herdr, store=store)
    team.state = {"a": {"sid": "a", "status": "idle"}, "other": {}}
    path = tmp_path / "a.jsonl"
    team.state["a"]["transcript"] = str(path)
    return team, rt, herdr, store, logs, path
