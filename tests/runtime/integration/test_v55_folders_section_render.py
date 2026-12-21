# codechi:test zit
from types import SimpleNamespace


def test_folders_section(runtime_session, tmp_path):
    ledger = tmp_path / "ledger"
    runtime_session.ports.files.ensure_folder(ledger)
    runtime_session.ports.files.write_text(ledger / "todo.md", "# Todo\n")
    team = SimpleNamespace(
        ledger=lambda name: ledger, scratchpad=lambda name: tmp_path / "scratchpad",
        tier_of=lambda name: None, assistants={"seat": {}}, assistant_home=lambda name: tmp_path / "home",
        session_links={}, m={"land": {"enabled": True, "v55": False}}, lab=False,
    )
    text = runtime_session.folders_section(team, {"lanes": {}}, "seat")
    assert "todo.md" not in text
    assert "task list" in text
