import pytest


@pytest.mark.parametrize("case", ["missing", "no-claude"])
def test_provision_claude(runtime_codeteam, monkeypatch, tmp_path, case):
    class FakeTeam:
        repo = tmp_path / "repo"
        home = tmp_path / "home"

    t = FakeTeam()
    for entry in ("agents", "skills", "hooks", "rules", "commands"):
        (t.home / "claude" / entry).mkdir(parents=True)
    (t.home / "claude" / "settings.json").write_text("{}\n")
    monkeypatch.setattr(runtime_codeteam, "say_line", lambda line: None)
    launch = tmp_path / "zwt" / "app"
    memory = tmp_path / "ledger" / "memory"
    if case != "missing":
        launch.mkdir(parents=True)

    got = runtime_codeteam.provision_claude(t, launch, memory)

    if case == "missing":
        assert got is False
        assert not launch.exists()
    else:
        assert got is True
        assert (launch / ".claude" / ".gitignore").read_text() == "*\n"
        assert (launch / ".claude" / "agents").resolve() == tmp_path / "home" / "claude" / "agents"
        assert (launch / ".claude" / "agent-memory").resolve() == tmp_path / "ledger" / "memory"
