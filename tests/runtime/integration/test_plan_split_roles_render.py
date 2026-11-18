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


def make_team(home, manifest):
    root = Path("/fixture/team")
    return SimpleNamespace(
        m=manifest, home=home, root=root, repo=root, manifest=Path("/fixture/team.toml"),
        product="example", title="Example", base="main", integration="integration", exchange="exchange",
        general=root / "general", lab=False, builder="Nagatha", guard="Kong", guard_per="push",
        rulings=root / "rulings.md", target="main", backup=False, batch=0, local_only=False,
        assistants={"Designer": {"role": "designer"}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [], tier_of=lambda name: None,
        staff=lambda: ["orc", "Designer"],
    )


@pytest.fixture(params=[
    pytest.param({"land": {"enabled": True, "v55": True}}, id="v55"),
    pytest.param({"land": {"enabled": True}}, id="v54"),
])
def rendered_roles(codeteam, tmp_path, monkeypatch, request):
    monkeypatch.setattr(codeteam, "TOOL_DIR", Path("/fixture/tools"))
    monkeypatch.setattr(codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(codeteam, "relink_claude", lambda t, lanes: None)
    team = make_team(tmp_path, request.param)
    codeteam.render_roles(team, {"lanes": {}})
    return {
        "designer": (team.home / "roles" / "Designer.md").read_text(),
        "orc": (team.home / "roles" / "orc.md").read_text(),
    }


def test_designer_start_is_full_milestone_paragraph(rendered_roles):
    paragraph = rendered_roles["designer"].split("## Start\n\n", 1)[1].split("\n\n", 1)[0]
    assert paragraph == (
        "On every wake, read the current milestone (the MOOT fact `current milestone example`), "
        "check it against the landing records (its work orders landed, open, bounced; "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml queue`; "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml findings --open`) and chase what blocks it. "
        "Then read the governing documents, the spec index and `/fixture/team/rulings.md`; "
        "end your turn and wait for the user."
    )


def test_orchestrator_found_work_bullet_follows_coordinator_question(rendered_roles):
    section = rendered_roles["orc"].split("## Your job\n\n", 1)[1].split("\n## ", 1)[0]
    lines = section.splitlines()
    question = next(i for i, line in enumerate(lines) if line.startswith("- A coordinator's question arrives "))
    assert lines[question + 1] == (
        "- You own found work: findings, fix-forwards, test moves, cleanups and small bugs. "
        "You handle them from the record, in lanes the milestone is not using, with milestone work orders always first. "
        "Only a truly new need goes to the designer, as one line; one that does not block the milestone waits on "
        "the `next review example` list."
    )


@pytest.mark.parametrize("role", ["designer", "orc"])
def test_rendered_role_has_no_template_delimiters(rendered_roles, role):
    assert "{{" not in rendered_roles[role]
    assert "}}" not in rendered_roles[role]
