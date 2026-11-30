import pytest


@pytest.mark.parametrize("case", ["missing", "jj-foreign-claude", "jj-no-claude"])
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
        (launch / ".jj").mkdir(parents=True)
    if case == "jj-foreign-claude":
        (launch / ".claude").mkdir()
        (launch / ".claude" / "PROJECT.md").write_text("# project\n")

    got = runtime_codeteam.provision_claude(t, launch, memory)

    if case == "missing":
        assert got is False
        assert not launch.exists()
    elif case == "jj-foreign-claude":
        assert got is False
        assert sorted(p.name for p in (launch / ".claude").iterdir()) == ["PROJECT.md"]
        assert (launch / ".claude" / "PROJECT.md").read_text() == "# project\n"
    else:
        assert got is True
        assert (launch / ".claude" / ".gitignore").read_text() == "*\n"
        assert (launch / ".claude" / "agents").resolve() == tmp_path / "home" / "claude" / "agents"
        assert (launch / ".claude" / "agent-memory").resolve() == tmp_path / "ledger" / "memory"
