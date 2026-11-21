from pathlib import Path
from types import SimpleNamespace

import pytest


L = "codeteam-land /fixture/team.toml"
LEGACY_DESIGNER = (
    f"{L} wo-cut orc <name>", f"{L} land <name>",
    f"{L} queue", f"{L} findings --open", "/fixture/team/rulings.md",
)
LEGACY_ORC = (
    f"{L} queue-run", f"{L} land-next <wo>", f"{L} land-hold <wo>",
    f"{L} land <wo> --with <wo2>", f"{L} validate-run", f"{L} promote [HASH]",
    f"{L} wo-cut orc <name>", f"{L} land <name>", f"{L} migrate-v54",
    "docs/design/SPEC-branch-flow-v5.4.md", "/fixture/team/rulings.md",
)


@pytest.fixture
def role_team(runtime_codeteam, tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", Path("/fixture/tools"))
    monkeypatch.setattr(runtime_codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(runtime_codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(runtime_codeteam, "relink_claude", lambda t, lanes: None)
    root = Path("/fixture/team")
    return SimpleNamespace(
        m={}, home=tmp_path, root=root, repo=root, manifest=Path("/fixture/team.toml"),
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


@pytest.mark.parametrize(
    "role,manifest,tokens,forbidden",
    [
        pytest.param("Designer", {"land": {"enabled": True, "v55": True}}, (
            f"{L} wo-cut orc <name> --paths <docs>", f"{L} join <name>",
        ), (" land <name>",), id="designer-v55"),
        pytest.param("orc", {"land": {"enabled": True, "v55": True}}, (
            f"{L} zit <zone>", f"{L} squash <zone>",
            f"{L} wo-cut orc <name> --paths", f"{L} join <name>",
            f"{L} zit orc", f"{L} squash orc", f"{L} approve <change>",
            f"{L} land-change", "--all", f"{L} land-verdict pass",
            f"{L} land-verdict fail --failure", "zone/<zone>",
        ), (" land <name>", "queue-run", "land-next", "land-hold"), id="orc-v55"),
        pytest.param("Designer", {"land": {"enabled": True}}, LEGACY_DESIGNER, (), id="designer-absent"),
        pytest.param("orc", {"land": {"enabled": True}}, LEGACY_ORC, (), id="orc-absent"),
        pytest.param("Designer", {"land": {"enabled": True, "v55": False}}, LEGACY_DESIGNER, (), id="designer-false"),
        pytest.param("orc", {"land": {"enabled": True, "v55": False}}, LEGACY_ORC, (), id="orc-false"),
        pytest.param("Designer", {"land": {"enabled": True, "v55": "true"}}, LEGACY_DESIGNER, (), id="designer-string"),
        pytest.param("orc", {"land": {"enabled": True, "v55": "true"}}, LEGACY_ORC, (), id="orc-string"),
        pytest.param("Designer", {"land": {"enabled": True, "v55": 1}}, LEGACY_DESIGNER, (), id="designer-integer"),
        pytest.param("orc", {"land": {"enabled": True, "v55": 1}}, LEGACY_ORC, (), id="orc-integer"),
    ],
)
def test_rendered_role_tokens(runtime_codeteam, role_team, role, manifest, tokens, forbidden):
    role_team.m = manifest
    runtime_codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / f"{role}.md").read_text()
    for token in tokens:
        assert token in text
    for token in forbidden:
        assert token not in text
    assert "{{" not in text
    assert "}}" not in text
