from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("has_todo", [pytest.param(False, id="no-todo"), pytest.param(True, id="existing-todo")])
def test_folders_section(runtime_codeteam, tmp_path, has_todo):
    ledger = tmp_path / "ledger"
    ledger.mkdir()
    if has_todo:
        (ledger / "todo.md").write_text("# Todo\n")
    team = SimpleNamespace(
        ledger=lambda name: ledger, scratchpad=lambda name: tmp_path / "scratchpad",
        tier_of=lambda name: None, assistants={"seat": {}}, assistant_home=lambda name: tmp_path / "home",
        session_links={}, m={"land": {"enabled": True}}, lab=False,
    )
    text = runtime_codeteam.folders_section(team, {"lanes": {}}, "seat")
    if has_todo:
        assert str(ledger / "retired") in text
        assert str(ledger / "todo.md") in text
        assert f"move the file to `{ledger / 'retired' / 'todo.md'}`" in text
        assert "never delete" in text
    else:
        assert "todo.md" not in text
        assert "task list" in text
