import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def role_team(codeteam, tmp_path, monkeypatch):
    monkeypatch.setattr(codeteam, "TOOL_DIR", tmp_path / "tools")
    monkeypatch.setattr(codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(codeteam, "relink_claude", lambda t, lanes: None)
    root = tmp_path / "team"
    return SimpleNamespace(
        m={}, home=tmp_path, root=root, repo=root,
        manifest=root / "team.toml", product="example", title="Example", base="main",
        integration="integration", exchange="exchange", general=root / "general", lab=False,
        builder="Nagatha", guard="Kong", guard_per="push", rulings=root / "rulings.md",
        target="main", backup=False, batch=0, local_only=False,
        assistants={"Backporter": {}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [],
        assistant_link_channel=lambda name, other: root / name / other,
        tier_of=lambda name: None, staff=lambda: ["orc", "Backporter"],
    )


def test_backporter_refusal_request_is_rendered_after_send(codeteam, role_team):
    codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / "Backporter.md").read_text()
    refusal = (
        '- A refused tool call or command (a permission prompt, a classifier or a hook) is never waited out: '
        'one `codeteam say Backporter Backporter REQUEST Orc-Example '
        '"BLOCKED <step>: <the refusal text, verbatim>"`, then stop.'
    )
    assert refusal in text
    section = text.split("## Where you work\n", 1)[1].split("\n## ", 1)[0]
    lines = section.splitlines()
    send = next(i for i, line in enumerate(lines) if line.startswith("- Send:"))
    assert lines[send + 1] == refusal
    assert "{{" not in text
    assert "}}" not in text
