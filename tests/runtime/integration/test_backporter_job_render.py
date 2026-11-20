import importlib.machinery
import importlib.util
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[3]
JOB = "Publisher: releases a promoted develop commit as one cleaned commit on main"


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
        manifest=root / "team.toml", product="example", title="Example", base="develop",
        integration="integration", exchange="exchange", general=root / "general", lab=False,
        builder="Nagatha", guard="Kong", guard_per="push", rulings=root / "rulings.md",
        target="main", backup=False, batch=0, local_only=False,
        assistants={"Backporter": {"job": JOB}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [],
        assistant_link_channel=lambda name, other: root / name / other,
        tier_of=lambda name: None, staff=lambda: ["orc", "Backporter"],
    )


@pytest.fixture
def backporter_role(codeteam, role_team):
    codeteam.render_roles(role_team, {"lanes": {}})
    return (role_team.home / "roles" / "Backporter.md").read_text()


def test_backporter_job_is_rendered_under_your_job(backporter_role):
    section = backporter_role.split("## Your job\n", 1)[1].split("\n## ", 1)[0]
    assert "Publisher: releases a promoted develop commit as one cleaned commit on main" in section


def test_backporter_ships_when_pushed_lands(backporter_role):
    section = backporter_role.split("## Your job\n", 1)[1].split("\n## ", 1)[0]
    assert "- When a PUSHED for `develop` lands on General, ship it as your job and your standing orders say." in section


def test_backporter_refuses_open_security_findings_onto_main(backporter_role):
    section = backporter_role.split("## Your job\n", 1)[1].split("\n## ", 1)[0]
    assert (
        "- Before each move onto `main`, check for open security findings: refuse a change that still carries one, "
        "naming the finding and its fix-forward order (rule 12)." in section
    )
    assert "open with Bob (Q-develop-publish-gate)" in section
    assert "only security gate" not in backporter_role
    assert "nothing else holds" not in backporter_role


def test_backporter_names_its_standing_orders(backporter_role):
    assert "Your standing orders are `BACKPORTER.md` in your working folder" in backporter_role


def test_backporter_role_carries_no_moot_lines(backporter_role):
    assert "github" not in backporter_role.lower()
    assert "leak" not in backporter_role.lower()
    assert "CLEAR <sha>" not in backporter_role
    assert "BLOCK <sha>" not in backporter_role
    assert re.search(r"\bCE\b", backporter_role) is None


def test_backporter_role_has_no_unrendered_placeholders(backporter_role):
    assert "{{" not in backporter_role
    assert "}}" not in backporter_role
