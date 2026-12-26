# codechi:test zit
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("token", ["`dan-proof-*`", "`dan-zit-*`", "`dan-base-reds-*`", "`dan-tool-check-*`"])
def test_folders_section(runtime_session, tmp_path, token):
    ledger = tmp_path / "ledger"
    runtime_session.ports.files.ensure_folder(ledger)
    runtime_session.ports.files.write_text(ledger / "todo.md", "# Todo\n")
    team = SimpleNamespace(
        ledger=lambda name: ledger, scratchpad=lambda name: tmp_path / "scratchpad",
        tier_of=lambda name: None, assistants={"seat": {}}, assistant_home=lambda name: tmp_path / "home",
        session_links={}, m={"land": {"enabled": True}}, lab=False,
    )
    text = runtime_session.folders_section(team, {"lanes": {}}, "seat")
    assert "todo.md" not in text
    assert "task list" in text
    scratchpad_step = next(line for line in text.splitlines() if line.partition(". ")[0].isdigit()
                           and f"`{tmp_path / 'scratchpad'}`" in line)
    assert token in scratchpad_step
