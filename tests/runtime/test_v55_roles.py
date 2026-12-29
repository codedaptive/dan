# codechi:test zit
import re
import shlex
from types import SimpleNamespace

import pytest
from role_team import render_all_role_templates


def test_landing_promotion_action_fields(lab_roles):
    text = lab_roles.cl.landing_promotion(lab_roles.team(False))
    assert "codeteam-land example.toml validate-run" in text
    assert "codeteam-land example.toml join <name>" in text
    assert "codeteam-land example.toml squash orc" in text
    assert "migrate-v54" not in text
    assert "codeteam-land example.toml land <name>" not in text


def test_landing_branch_rows(lab_roles):
    rows = lab_roles.cl.branch_rows(lab_roles.team(False))
    assert all(token in rows for token in ("`main`", "`integration`", "`zone/<zone>`", "`join`", "`squash`"))
    assert "Stage 4" not in rows and "Stage 7" not in rows


def test_land_role_values(lab_roles):
    values = lab_roles.cl.land_role_values(lab_roles.team(False))
    assert "zone_kong_review" in values
    assert not {"land_branches", "kong_move_over", "land_onto", "rounds_hold", "promotion_bullet",
                "changelogs", "kong_changelog_step"} & values.keys()


@pytest.mark.parametrize("lab,branch", [(True, "`main`"), (False, "`integration`")])
def test_lane_folder_paths_and_branch(lab, branch, lab_roles):
    text = lab_roles.cl.folders_section(lab_roles.team(lab), {"lanes": {"alpha": {}}}, "alpha")
    assert all(token in text for token in (branch, "team/wo/alpha", "ledgers/alpha/reports/archive"))


@pytest.mark.parametrize("manifest,detached", [
    pytest.param({"land": {"enabled": True}}, True, id="landing"),
    pytest.param({}, False, id="non-landing"),
])
def test_design_folder_checkout(lab_roles, manifest, detached):
    t = lab_roles.team(False)
    t.m = manifest
    t.staff = lambda: ["orc"]
    t.tier_of = lambda name: "design"
    t.tier_wt = lambda tier: t.repo
    t.tier_branch = lambda tier: t.base
    t.tiers = lambda: ["design"]
    text = lab_roles.cl.folders_section(t, {"lanes": {}}, "orc")
    assert ("detached at the tip of `main`" in text) is detached
    assert ("on `main`" in text) is not detached


def team(builder="", guard="", assistants=None):
    a = assistants or {}
    return SimpleNamespace(builder=builder, guard=guard, assistants=a, orc_name=lambda: "Orc-X",
                           managed=lambda n: not a.get(n, {}).get("external", False))


def test_ready_and_base_recipients(runtime_session):
    solo = team()
    assert runtime_session.ready_recipients(solo, "Orc-X") == "Orc-X"
    assert runtime_session.tier_recipient(solo) == "Orc-X"
    full = team("Nagatha", "Kong", {"Backporter": {}, "Ext": {"role": "backporter", "external": True},
                                    "Designer-X": {"role": "designer"}})
    assert runtime_session.ready_recipients(full, "Kong") == "Orc-X,Nagatha"
    assert runtime_session.base_recipients(full) == "Kong,Backporter"
    assert runtime_session.base_recipients(team("Nagatha")) == "Orc-X"


@pytest.mark.parametrize("mode", ["send-back", "fix-forward"])
def test_kong_and_zone_review_instructions(runtime_session, mode):
    values = runtime_session._review_values(SimpleNamespace(m={"review": mode}, cmd=lambda word: f"codeteam {word}", guard="Kong", orc_name=lambda: "Orc"), "land")
    kong = values["kong_code_findings"]
    assert ("land send-back" in kong) == (mode == "send-back")
    assert ("--kind boundary" in kong) == (mode == "fix-forward")
    assert ("FIX-FORWARD" in values["zone_kong_review"]) == (mode == "fix-forward")
    assert "{{" not in "".join(values.values())


@pytest.mark.parametrize("scripted", [True, False])
def test_zone_template_precedence(runtime_session, shared_files, scripted):
    folder = runtime_session.ROLES_DIR
    shared_files.ensure_folder(folder)
    for name in ("zone-v55-scripted.md", "zone-v55.md", "zone-land.md", "zone.md"):
        shared_files.write_text(folder / name, "")
    t = SimpleNamespace(m={"land": {"enabled": True, "approval": "scripted" if scripted else "kong"}})
    expected = "zone-v55-scripted.md" if scripted else "zone-v55.md"
    assert runtime_session._lane_template(t, "cli", {}) == folder / expected


@pytest.mark.parametrize("land,expected", [
    ({}, None),
    ({"root_files": ["jin.toml"]}, "it for the zone's unit and zone checks"),
    ({"jin": "2", "root_files": ["jin.toml"]}, "it for the zone's unit and zone checks"),
    ({"jin": 2}, "its commit"),
    ({"jin": 2, "root_files": ["jin.toml"]}, "its commit"),
])
def test_scripted_proof_target(runtime_session, land, expected):
    t = SimpleNamespace(m={"land": {"approval": "scripted", **land}})
    review = runtime_session.approval_role_values(t)["zone_kong_review"]
    if expected is None:
        assert "ccjin" not in review
    else:
        assert "`ccjin prove --level zit` passes" in review


def test_kong_files_only_own_findings(lab_roles):
    t = lab_roles.team(False)
    t.m["review"] = "fix-forward"
    values = lab_roles.cl._review_values(t, "land")
    step = values["kong_code_findings"]
    assert "file only your own code findings" in step
    assert "files each `FIX-FORWARD:` line" in step and "file none of those by hand" in step
    assert "the lead returned in the squash message" not in step
    rows = values["kong_finding_rows"]
    assert "File your own code finding" in rows and "FIX-FORWARD:" not in rows


@pytest.mark.parametrize("approval,review,lab", [
    ("kong", "fix-forward", False),
    ("scripted", "send-back", False),
    ("scripted", "fix-forward", True),
])
def test_zone_squash_findings(lab_roles, approval, review, lab):
    t = lab_roles.team(lab)
    t.m["land"].update(approval=approval)
    t.m["review"] = review
    text = lab_roles.cl.land_role_values(t)["zone_kong_review"]
    assert "landing tool files each `FIX-FORWARD:` line of the squash message at publish" in text
    assert "one line each, at column 0" in text
    assert "`FIX-FORWARD: <file:line> sev <1-3> (<zone>) <kind>: <what>`" in text
    assert "spec, architecture, boundary, layer, security, test, comment, convention or other" in text
    assert ("Kong" in text) == (approval == "kong")
    assert "send-back" not in text and "in his approval" not in text


@pytest.mark.parametrize("lab", [pytest.param(False, id="team"), pytest.param(True, id="lab")])
@pytest.mark.parametrize("land,selected", [
    pytest.param({}, "all", id="non-landing"),
    pytest.param({"enabled": True, "approval": "kong"}, "zone", id="kong"),
    pytest.param({"enabled": True, "approval": "scripted"}, "none", id="scripted"),
])
def test_all_role_templates_render_without_placeholders(runtime_session, shared_files, render_team, monkeypatch, lab, land, selected):
    t, templates, seen, selected_lanes = render_all_role_templates(
        runtime_session, shared_files, render_team, monkeypatch, lab, land, selected
    )
    if land.get("enabled"):
        orc = shared_files.read_text(t.home / "roles/orc.md")
        assert "codeteam-land example.toml join <name>" in orc
        assert "codeteam-land example.toml squash orc" in orc
        assert "migrate-v54" not in orc
        nagatha = shared_files.read_text(t.home / "roles/nagatha.md")
        assert "codeteam-land example.toml combined-tests-run" in nagatha
        assert "g7-run" not in nagatha
        assert "g7-check" not in nagatha
    if "zone" in selected_lanes:
        assert "Coordinator-zone" in shared_files.read_text(t.home / "roles/zone.md")
    at = "detached at the tip of `main`" if land.get("enabled") else "on `main`"
    for seat in ("orc", "designer", "backporter", "model-coordinator"):
        assert at in shared_files.read_text(t.home / f"roles/{seat}.md"), seat
    assert "refs/heads/main:refs/heads/main" in shared_files.read_text(t.home / "roles/backporter.md")
    values = runtime_session.common_values(t)
    handoff = values["handoff"]
    timing_rule = values.get("timing_rule")
    assert timing_rule
    rendered = shared_files.glob(t.home / "roles", "*.md")
    assert rendered, str(t.home / "roles")
    for path in rendered:
        text = shared_files.read_text(path)
        assert text.count(timing_rule) == 1, str(path)
        assert not re.findall(r"\{\{\w+\}\}", text), str(path)
        assert f"`{handoff}`" in text, str(path)
        assert "handoff file" not in text, str(path)
        assert "handoff.md" not in text, str(path)
    assert templates <= seen, sorted(templates - seen)


@pytest.mark.parametrize("lab", [pytest.param(False, id="team"), pytest.param(True, id="lab")])
@pytest.mark.parametrize("land,selected", [
    pytest.param({}, "all", id="non-landing"),
    pytest.param({"enabled": True, "approval": "kong"}, "zone", id="kong"),
    pytest.param({"enabled": True, "approval": "scripted"}, "none", id="scripted"),
])
def test_rendered_decision_commands_parse(runtime_session, shared_files, render_team, monkeypatch, lab, land, selected):
    from codeteam2.parser import parser

    t, _, _, _ = render_all_role_templates(runtime_session, shared_files, render_team, monkeypatch, lab, land, selected)
    tool = str(runtime_session.TOOL_DIR / "v2" / "bin" / "codeteam2")
    pattern = re.compile(r"([^\s`]*codeteam2)\s+((?:deci[\w-]*|milestone[\w-]*)\b[^`\n]*)")
    verbs = set()
    for path in shared_files.glob(t.home / "roles", "*.md"):
        text = shared_files.read_text(path)
        assert not re.search(r"(?<![\w-])codeteam (?:decide|decisions|milestone)(?!\w)", text), str(path)
        for match in pattern.finditer(text):
            command = match.group(0)
            assert match.group(1) == tool, f"{path}: invalid command {command}"
            args = shlex.split(re.sub(r"<[^>]+>", "sample", match.group(2)))
            verbs.add(args[0])
            if args[0] == "decide" and len(args) == 2:
                args.extend(["subject", "text"])
            try:
                parser().parse_args(args)
            except SystemExit:
                pytest.fail(f"{path}: invalid command {command}")
    assert {"decide", "decisions", "milestone-status"} <= verbs
