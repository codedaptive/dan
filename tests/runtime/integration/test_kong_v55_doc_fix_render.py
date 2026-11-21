from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def role_team(runtime_codeteam, tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", Path("/fixture/tools"))
    monkeypatch.setattr(runtime_codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(runtime_codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(runtime_codeteam, "relink_claude", lambda t, lanes: None)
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


@pytest.mark.parametrize(
    "role,v55,tokens",
    [
        pytest.param("zone", True, (
            "/fixture/tools/bin/codeteam-land /fixture/team.toml squash cli --fixes "
            "<finding id or slow#N> [--fixes <...>] [-m <message>]",
            "exit 1", "`doc-fix`",
        ), id="zone-v55"),
        pytest.param("kong", True, (
            'finding <change> --zone <zone> --where <file> --severity <1-3> --kind convention --what "small-files rule <n>: <what>"',
            "jj squash --from <fix> --into <squash>",
            "jj workspace remove",
            "jj interdiff",
            "approve <change> <reviewed> --with-fix <fix>",
        ), id="kong-v55"),
        pytest.param("zone", False, (
            "roles/", "docs/design/", "rules/",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml doc-fix",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml finding",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml land <wo> --fixes <finding-id>",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml wo-tag <wo> --fixes <finding-id>",
        ), id="zone-v54"),
        pytest.param("kong", False, (
            "roles/", "docs/design/", "rules/",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml doc-fix <wo> -m <message>",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml finding",
        ), id="kong-v54"),
    ],
)
def test_rendered_role_tokens(runtime_codeteam, role_team, monkeypatch, role, v55, tokens):
    role_team.m = {"land": {"enabled": True, "v55": v55}}
    lanes = {"lanes": {}}
    if role == "zone":
        role_team.lane_channel = lambda name: role_team.root / name / "channel"
        role_team.lane_class_of = lambda name: ("", "", "coder")
        role_team.unit_wt = lambda name, feature: role_team.root / name / feature
        role_team.prefix = "example-"
        monkeypatch.setattr(runtime_codeteam, "lane_wt", lambda t, name, rec: t.root / name)
        monkeypatch.setattr(runtime_codeteam, "lane_cwd", lambda t, name, rec: t.root / name)
        monkeypatch.setattr(runtime_codeteam, "lane_branch", lambda t, name, rec: t.prefix + name)
        monkeypatch.setattr(runtime_codeteam, "branch_rows", lambda t, lane_branch="Lane branches": "")
        monkeypatch.setattr(runtime_codeteam, "coord_name", lambda name: "Simms")
        lanes = {"lanes": {"cli": {"role": "zone", "path": ".", "job": "", "guide": "/fixture/guide.md"}}}
    runtime_codeteam.render_roles(role_team, lanes)
    text = (role_team.home / "roles" / ("cli.md" if role == "zone" else "Kong.md")).read_text()
    for token in tokens:
        assert token in text
    if role == "kong" and v55:
        prefix = "| First review | `"
        assert prefix in text
        show_row = text.split(prefix, 1)[1].split("`", 1)[0]
        assert show_row.endswith(" show <change>")
        land = show_row.removesuffix(" show <change>")
        assert f"| `{land} approve <change> <reviewed> --with-fix <fix>` |" in text
        assert "approve the squash at its new commit" not in text
        assert "then approve at the new commit" not in text
        approval = "the commit you reviewed and your fix"
        fold = "jj squash --from <fix> --into <squash>"
        assert text.count(approval) == 1
        assert text.count(fold) == 1
        assert text.index(approval) < text.index(fold)
        command = "approve <change> <reviewed> --with-fix <fix>"
        assert command in text
        assert text.index(command) < text.index(fold)
        heading = "### A squash moved by a publish"
        assert heading in text
        section = text.split(heading, 1)[1]
        assert "###" in section
        assert command in section.split("###", 1)[0]
    if role == "kong" and not v55:
        assert "Stage 3: review before landing" in text
        assert "comment-integrity subagent" not in text
        assert "Except a spec or rule finding (below), a comment, doc or test-group finding is not recorded" in text
        assert (
            "a test moved into the unit group, a role text under `roles/`, which the code reads); record that as a code "
            "finding (D574, D576): it goes back." in text
        )
        assert (
            "doc-fix also refuses a spec or rule `.md` file under `docs/design/` or `rules/`, but a finding in one does "
            "not send the work order back: revert your own edit to that file, run "
            "`/fixture/tools/bin/codeteam-land /fixture/team.toml doc-fix <wo> -m <message>` again for your other fixes, "
            "and record the finding with "
            "`/fixture/tools/bin/codeteam-land /fixture/team.toml finding` after the work order lands, as a fix-forward "
            "for the file's owner." in text
        )
        assert "after publish" not in text
        assert "or a spec or rule `.md` file under `docs/design/` or `rules/`); record that as a code finding" not in text
    if role == "zone" and not v55:
        assert "Except a spec or rule finding (below), Kong fixes comment, doc and test-group findings himself" in text
        assert (
            "doc-fix refuses what is code (a docstring, a doc test, a directive comment, a test moved into the unit "
            "group, a role text under `roles/`, which the code reads): Kong records a finding in one of those as a code "
            "finding, and it comes back to you." in text
        )
        assert (
            "doc-fix also refuses a spec or rule `.md` file under `docs/design/` or `rules/`, but a finding in one does "
            "not send the work order back: Kong reverts his own edit to that file, runs "
            "`/fixture/tools/bin/codeteam-land /fixture/team.toml doc-fix` again for his other fixes, and records the "
            "finding with "
            "`/fixture/tools/bin/codeteam-land /fixture/team.toml finding` after the work order lands, as a fix-forward "
            "for the file's owner." in text
        )
        assert "after publish" not in text
        assert (
            "or a spec or rule `.md` file under `docs/design/` or `rules/`): Kong records a finding in one of those as a "
            "code finding" not in text
        )
    assert "{{" not in text
    assert "}}" not in text
