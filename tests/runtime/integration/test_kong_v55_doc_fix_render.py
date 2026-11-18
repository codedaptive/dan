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
    monkeypatch.setattr(codeteam, "TOOL_DIR", Path("/fixture/tools"))
    monkeypatch.setattr(codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(codeteam, "relink_claude", lambda t, lanes: None)
    root = Path("/fixture/team")
    return SimpleNamespace(
        m={"land": {"enabled": True, "v55": True}}, home=tmp_path, root=root, repo=root,
        manifest=Path("/fixture/team.toml"), product="example", title="Example", base="main",
        integration="integration", exchange="exchange", general=root / "general", lab=False,
        builder="Nagatha", guard="Kong", guard_per="push", rulings=root / "rulings.md",
        target="main", backup=False, batch=0, local_only=False,
        assistants={"Kong": {"role": "kong"}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [],
        assistant_link_channel=lambda name, other: root / name / other,
        tier_of=lambda name: None, staff=lambda: ["orc", "Kong"],
    )


@pytest.fixture
def kong_text(codeteam, role_team):
    codeteam.render_roles(role_team, {"lanes": {}})
    return (role_team.home / "roles" / "Kong.md").read_text()


@pytest.mark.parametrize(
    "required",
    [
        "comment-integrity subagent",
        "test-mover helper",
        "first review is the whole review",
        "finding graders",
        "one full list",
        "the code findings alone",
        "a doc test, a Python docstring, a compiled snippet",
        "changing no assertion",
        "Only the moved tests run again",
        "a moved test that fails is a code finding",
        "made as an RWT is",
        "jj squash --from <fix> --into <squash>",
        "jj workspace remove",
        "keeps its change ID",
        "until none of the zone's request folders is open",
        "no send-back, no second full review and no rebuild",
        "jj interdiff",
        "misfiled-test findings",
        "at the re-review after the rework",
        "as fixed by you",
        "as gone",
        "12c82fd6",
        "where the fix is made",
        "before you record your approval",
        "the commit you reviewed and your fix",
        "exactly your recorded fix",
        "before Nagatha takes it",
    ],
)
def test_v55_kong_doc_fix_text(kong_text, required):
    assert required in kong_text


@pytest.mark.parametrize("obsolete", ["f29fc253", "df918012", "9ca6b4a5", "S-61", "S-62", "S-63", "S-64"])
def test_v55_kong_omits_replaced_rulings(kong_text, obsolete):
    assert obsolete not in kong_text


def test_v55_kong_does_not_approve_after_fold(kong_text):
    approval = "the commit you reviewed and your fix"
    fold = "jj squash --from <fix> --into <squash>"
    assert kong_text.count(approval) == 1
    assert kong_text.count(fold) == 1
    assert kong_text.index(approval) < kong_text.index(fold)
    assert "approve the squash at its new commit" not in kong_text
    assert "then approve at the new commit" not in kong_text


def test_v55_kong_has_no_unrendered_placeholders(kong_text):
    assert "{{" not in kong_text
    assert "}}" not in kong_text


def test_v54_kong_renders_legacy_landing_template(codeteam, role_team):
    role_team.m = {"land": {"enabled": True}}
    codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / "Kong.md").read_text()
    assert "Stage 3: review before landing" in text
    assert "comment-integrity subagent" not in text
