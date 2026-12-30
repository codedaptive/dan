# codechi:test zit
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.paths.env_name import env_name
from seat_role_team import seat_role_team  # noqa: F401


@pytest.fixture
def lab_roles(runtime_session):
    def team(lab):
        ns = SimpleNamespace(
            manifest="example.toml",
            lab=lab,
            base="main",
            integration="integration",
            m={"land": {"enabled": True}, "seats": {"reviewer": "Kong", "lander": "Nagatha"}},
            guard="Kong",
            orc_name=lambda: "Orc",
            ledger=lambda name: Path("ledgers") / name,
            cmd=lambda name: f"codeteam {name}",
            root=Path("team"),
            assistants={},
            session_links={},
            tier_of=lambda name: None,
            scratchpad=lambda name: Path("scratch") / name,
            product="Example",
            title="Example",
            exchange="exchange",
            general="general",
            repo=Path("repo"),
            int_wt=lambda: Path("int"),
            ex_wt=lambda: Path("ex"),
            builder="Nagatha",
            spec_authors=lambda: ["Orc"],
            designers=lambda: [],
            assistant_channel=lambda name: f"ch-{name}",
            rulings=Path("rulings"),
            home=Path("home"),
            target="main",
            guard_per="land",
            mirror_remote="none",
        )
        return ns

    return SimpleNamespace(cl=runtime_session, team=team)


@pytest.mark.parametrize("lab,branch", [(True, "`main`"), (False, "`integration`")])
def test_lane_folder_paths_and_branch(lab, branch, lab_roles):
    text = lab_roles.cl.folders_section(lab_roles.team(lab), {"lanes": {"alpha": {}}}, "alpha")
    assert all(token in text for token in (branch, "team/wo/alpha"))


def team(builder="", guard="", assistants=None):
    a = assistants or {}
    return SimpleNamespace(builder=builder, guard=guard, assistants=a, orc_name=lambda: "Orc-X",
                           managed=lambda n: not a.get(n, {}).get("external", False))


def test_ready_recipients(runtime_session):
    solo = team()
    assert runtime_session.ready_recipients(solo, "Orc-X") == "Orc-X"
    assert runtime_session.tier_recipient(solo) == "Orc-X"
    full = team("Nagatha", "Kong", {"Backporter": {}, "Ext": {"role": "backporter", "external": True},
                                    "Designer-X": {"role": "designer"}})
    assert runtime_session.ready_recipients(full, "Kong") == "Orc-X,Nagatha"


@pytest.mark.parametrize("mode", ["send-back", "fix-forward"])
def test_kong_and_zone_review_instructions(runtime_session, mode):
    values = runtime_session._review_values(SimpleNamespace(m={"review": mode, "seats": {"reviewer": "Kong", "lander": "Nagatha"}}, cmd=lambda word: f"codeteam {word}", guard="Kong", orc_name=lambda: "Orc"), "land")
    kong = values["kong_code_findings"]
    assert ("land send-back" in kong) == (mode == "send-back")
    assert ("--kind boundary" in kong) == (mode == "fix-forward")
    assert ("land send-back" in values["zone_kong_review"]) == (mode == "send-back")
    assert "{{" not in "".join(values.values())


@pytest.mark.parametrize("scripted", [True, False])
def test_zone_template_precedence(runtime_session, shared_files, scripted):
    folder = runtime_session.ROLES_DIR
    shared_files.ensure_folder(folder)
    for name in ("zone-v55-scripted.md", "zone-v55.md", "zone-land.md", "zone.md"):
        shared_files.write_text(folder / name, "")
    t = SimpleNamespace(m={"land": {"v55": True, "enabled": True, "approval": "scripted" if scripted else "kong"}})
    expected = "zone-v55-scripted.md" if scripted else "zone-v55.md"
    assert runtime_session._lane_template(t, "cli", {}) == folder / expected


@pytest.mark.parametrize("land,expected", [
    ({}, None),
    ({"jin": 2, "root_files": ["jin.toml"]}, "it for the zone's unit and zone checks"),
    ({"jin": "2"}, None),
    ({"jin": 0}, None),
    ({"jin": 2}, "its commit"),
    ({"jin": 2, "root_files": ["jin.toml"]}, "its commit"),
], ids=["no-land", "root-files", "jin-str", "jin-0", "jin-2", "jin-2-root-files"])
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


@pytest.mark.parametrize("approval,review", [
    pytest.param("scripted", "fix-forward", id="scripted"),
    pytest.param("kong", "send-back", id="kong-send-back"),
    pytest.param("kong", "fix-forward", id="kong-fix-forward"),
])
@pytest.mark.parametrize("jin", [0, 2], ids=["default", "jin"])
def test_zone_request_review_instructions(runtime_session, seat_role_team, approval, review, jin):
    seat_role_team.m["land"].update(approval=approval, jin=jin)
    seat_role_team.m["review"] = review
    seat_role_team.mirror_remote = "none"
    values = runtime_session.common_values(seat_role_team)
    values.update(runtime_session.ccjin_values(seat_role_team, {"path": "lib/app"}, values["ccjin"]))
    values.update(dict.fromkeys(("lane", "coord", "job", "cwd", "walls", "guide", "ledger", "lane_channel"), "fixture"))
    template = Path(__file__).resolve().parents[3] / "roles" / "zone-v55.md"
    text = runtime_session.render(template.read_text(), values)
    brief = text.split("## Your leads' commands", 1)[1].split("\n## ", 1)[0]
    after_plan = brief.split(f"{values['plan_check']} <wo>", 1)[1]
    assert "change-reviewer" in after_plan
    assert "spec-guard-check" in after_plan
    assert "FIX-FORWARD: <file:line> sev <1-3> (<zone>) <kind>: <what>" not in text
    assert "--fixes <finding id or slow#N>" in text
    approval_text = text.split("6. **Approval review:**", 1)[1].split("\n7.", 1)[0]
    assert not re.search(r"each finding reaches you as a FIX-FORWARD request", approval_text, re.I)
    assert not re.search(r"queue each fix-forward request as your zone's next work order", approval_text, re.I)
    assert not re.search(r"comes to you as a FIX-FORWARD request", approval_text, re.I)
    if review == "fix-forward":
        assert "advisory for the designer" in approval_text
        assert "FIX-FORWARD request" not in approval_text
    if jin == 0:
        assert "make zone-test-one" in brief
    else:
        assert "ccjin prove --level zut --plan" in brief
        assert "ccjin show" in brief
        assert "ccjin prove --level zut" in brief


@pytest.mark.parametrize("remote,expected", [
    pytest.param(None, "This team keeps its branches local.", id="without-mirror"),
    pytest.param("https://user:tok3n@host.example/team/m.git",
                 "Every branch ccdan moves is pushed to `https://host.example/team/m.git` as a backup; `main` is pushed by whoever ships it.",
                 id="credentials-redacted"),
])
def test_common_values_without_mirror_remote(runtime_session, seat_role_team, branch_git, remote, expected):
    if remote is None:
        del seat_role_team.mirror_remote
    else:
        seat_role_team.mirror_remote = remote
        branch_git("", "")
    values = runtime_session.common_values(seat_role_team)
    assert values["backup_note"] == expected
    assert "tok3n" not in values["backup_note"]


@pytest.mark.parametrize("name,role,landing,approval,review,session,interface,prefix,designer", [
    pytest.param("Kong", "kong", True, "kong", "fix-forward", True, "fix-forward", None, True, id="kong-v55"),
    pytest.param("Kong", "kong", True, "kong", None, True, "send-back", None, True, id="kong-v55-send-back"),
    pytest.param("Kong", "kong", True, "scripted", None, True, "scripted", None, True, id="kong-v55-scripted"),
    pytest.param("Nagatha", "nagatha", True, "kong", None, True, None, None, True, id="nagatha-v55"),
    pytest.param("Perkins", "perkins", True, "kong", None, True, None, None, True, id="perkins-land"),
    pytest.param("Kong", "kong", False, "kong", None, False, "v1", None, True, id="kong-v1"),
    pytest.param("Kong", "kong", False, "kong", None, False, "v1", None, False, id="kong-v1-no-designer"),
    pytest.param("Nagatha", "nagatha", False, "kong", None, False, None, None, True, id="nagatha-v1"),
    pytest.param("Perkins", "perkins", False, "kong", None, False, None, None, True, id="perkins-v1"),
    pytest.param("Kong", "kong", True, "kong", None, True, None, "DAN_", True, id="kong-v55-prefixed"),
    pytest.param("Designer-Q", "designer", True, "kong", None, False, None, None, True, id="designer-advisories"),
    pytest.param("Backporter", "backporter", True, "kong", None, False, None, None, True, id="backporter"),
    pytest.param("Helper", "generic", True, "kong", None, False, None, None, True, id="generic-assistant"),
])
def test_render_assistant_roles(runtime_session, seat_role_team, shared_files, monkeypatch, name, role, landing, approval, review, session, interface, prefix, designer):
    root = Path(__file__).resolve().parents[3] / "roles"
    shared_files.ensure_folder(runtime_session.ROLES_DIR / "assistants")
    shared_files.write_text(runtime_session.ROLES_DIR / "orchestrator.md", (root / "orchestrator.md").read_text())
    shared_files.write_text(runtime_session.ROLES_DIR / "assistant.md", (root / "assistant.md").read_text())
    shared_files.write_text(runtime_session.ROLES_DIR / "delivery-ownership.md", (root / "delivery-ownership.md").read_text())
    for template in (root / "assistants").glob("*.md"):
        shared_files.write_text(runtime_session.ROLES_DIR / "assistants" / template.name, template.read_text())
    seat_role_team.m["land"].update(enabled=landing, approval=approval)
    if review is not None:
        seat_role_team.m["review"] = review
    seat_role_team.mirror_remote = "none"
    seat_role_team.m["seats"] = {"reviewer": "Kong", "lander": "Nagatha", "security_reviewer": "Perkins"}
    seat_role_team.assistants = {
        "Kong": {"role": "kong"}, "Nagatha": {"role": "nagatha"},
        "Perkins": {"role": "perkins"},
    }
    if designer:
        seat_role_team.assistants["Designer-Q"] = {"role": "designer"}
    if role in {"backporter", "generic"}:
        seat_role_team.assistants[name] = {"role": role}
    if role == "backporter":
        seat_role_team.m["tool_owner"] = True
    seat_role_team.builder, seat_role_team.guard = "Nagatha", "Kong"
    seat_role_team.designers = lambda: [n for n, a in seat_role_team.assistants.items() if a.get("role") == "designer"]
    seat_role_team.spec_authors = lambda: ["Bob", *seat_role_team.designers(), seat_role_team.orc_name()]
    seat_role_team.staff = lambda: ["orc", *seat_role_team.assistants]
    if prefix:
        monkeypatch.setattr("dan.runtime.role_values.env_name", lambda key: prefix + key)
    runtime_session.render_roles(seat_role_team, {"lanes": {}})
    text = shared_files.read_text(seat_role_team.home / "roles" / f"{name}.md")
    assert text.count("\n## Cold-start recovery\n") == 1
    recovery = text.split("\n## Cold-start recovery\n", 1)[1].split("\n## ", 1)[0]
    assert recovery.count(str(seat_role_team.ledger(name) / "reports" / "handoff.md")) == 1
    for number, tokens in ((1, ("role", "handoff")), (2, ("moot", "journal")), (3, ("transcript",))):
        step = next(line.lower() for line in recovery.splitlines() if line.startswith(f"{number}. "))
        assert all(token in step for token in tokens)
    assert all(token in recovery.lower() for token in ("mail", "hold"))
    if role == "backporter":
        delivery = text.split("\n## Assigned downstream delivery\n", 1)[1].split("\n## ", 1)[0]
        assert all(token in delivery for token in ("candidate.yml", "release.yml", "run ID"))
        assert all(token in delivery.lower() for token in (
            "explicitly assigned", "within your authorized folders", "for access before editing",
            "monitor", "failure", "completion", "keep their checks, signing and approvals",
            "no change to a dan harness, gate or hook", "never retry or rerun it automatically",
        ))
        resume = next(line.lower() for line in delivery.splitlines() if "resume monitoring" in line.lower())
        assert all(token in resume for token in (
            "if the run is still open", "same run id from your handoff", "already terminal",
            "read the recorded result", "do not dispatch it again",
        ))
        assert any("no watcher" in line.lower() and "team mail" in line.lower() for line in text.splitlines())
        assert "\n## Requests from other teams\n" in text
        assert "\n## Helpers\n" not in text
    if interface == "scripted":
        assert "Interface sync:" not in text
        assert "boundary finding, severity 1" in runtime_session.land_role_values(seat_role_team)["kong_interface_flaw"]
    elif interface:
        line = next(line for line in text.splitlines() if "Interface sync:" in line)
        if interface == "fix-forward":
            assert "the squash still lands" in line
            assert "boundary finding, severity 1" in line
        elif interface == "send-back":
            assert "nothing lands" in line
            assert "the squash still lands" not in line
        else:
            assert "boundary finding" not in line
            assert "lands" not in line
    if session:
        if prefix:
            assert "`DAN_CODETEAM_SESSION=Kong`" in text
        else:
            assert f"`{env_name('CODETEAM_SESSION')}={name}`" in text
        assert "CCDAN_SESSION" not in text
    if not landing and role in {"kong", "perkins", "nagatha"}:
        if designer:
            assert "one NOTE to Designer-Q" in text
        else:
            assert "the report to Orc-Example is enough" in text
    if not landing and role == "kong":
        assert "the same for `promote`" not in text
    if not landing and role == "nagatha":
        assert "promote <feature>" not in text
        assert "{{promote}}" not in text
    assert "{{" not in text
    if role == "designer":
        advisory = text.split("Integration review advisories", 1)[1].split("\n## ", 1)[0]
        assert "On a branch-flow v5.5 team only" in advisory
        assert "FIX-FORWARD <id>" in advisory
        assert "findings --open" in advisory
        assert "Orc-Example" in advisory
        assert re.search(r"\bdismiss\w*[^.\n]{0,120}\breason\b|\breason\b[^.\n]{0,120}\bdismiss\w*", advisory, re.I)
        assert re.search(r"\bauthori[sz]\w*[^.\n]{0,120}(?:\bid\b|\bids\b)|(?:\bid\b|\bids\b)[^.\n]{0,120}\bauthori[sz]\w*", advisory, re.I)
        assert re.search(r"\b(?:forward|send)\w*[^.\n]{0,120}\bauthori[sz]\w*[^.\n]{0,120}\bOrc-Example\b|\bauthori[sz]\w*[^.\n]{0,120}\b(?:forward|send)\w*[^.\n]{0,120}\bOrc-Example\b", advisory, re.I)
    if role in {"kong", "perkins"} or (role == "nagatha" and not landing):
        assert not re.search(r"(?:it becomes|finding becomes|it reaches .* as) a fix-forward (?:work )?order", text, re.I)
        assert "Orc-Example" in text
        assert "severity" in text
        assert "--kind security" in text if landing else "file" in text and "line" in text
    if role == "kong" and landing:
        assert "--where <file:line>" in text
        assert "--zone <zone>" in text
        assert not re.search(r"filing it opens the FIX-FORWARD request", text, re.I)
        filing = next(line for line in text.splitlines() if "duplicate" in line and "NOTE" in line)
        assert re.search(r"group[^.\n]{0,100}open", filing, re.I)
        assert re.search(r"(?:none|no)[^.\n]{0,100}duplicate", filing, re.I)
        assert ("nothing by hand" if approval == "scripted" else "no NOTE by hand") in filing
        security = next(line for line in text.splitlines() if "severity" in line and "owning zone" in line and "NOTE" in line)
        assert "Orc-Example" in security
        assert "file:line" in security
    if role == "perkins" and landing:
        filing = next(line for line in text.splitlines() if "FIX-FORWARD <id>" in line)
        assert "Designer-Q" in filing and "nothing by hand" in filing
        security = next(line for line in text.splitlines() if "owning zone" in line and "NOTE" in line)
        assert all(token in security for token in ("Orc-Example", "severity", "file:line"))
    if role == "nagatha" and landing:
        review_text = text.split("### Review after each publish", 1)[1].split("## Commands", 1)[0]
        assert "--same-as <id>" in review_text
        assert "--zone <zone>" in review_text
        assert "file:line" in review_text
        assert "severity" in review_text
        assert "Orc-Example" in review_text
        assert "Designer-Q" in review_text
        assert re.search(r"FIX-FORWARD\s+<(?:id|fid)>", review_text, re.I)
        filing = next(line for line in review_text.splitlines() if "duplicate" in line and "NOTE" in line)
        assert all(token in filing for token in ("daily", "docs", "group", "when the group opens"))
        assert re.search(r"(?:one|1)\s+`?NOTE`?[^.\n]{0,150}\bgroup|\bgroup[^.\n]{0,150}(?:one|1)\s+`?NOTE`?", filing, re.I)
        assert re.search(r"additional member[^.\n]{0,100}sends no NOTE", filing, re.I)
        assert re.search(r"duplicate[^.\n]{0,100}sends no NOTE", filing, re.I)
        assert "nothing by hand" in filing
        security = filing.split("A security finding (kind `security`)", 1)[1].split("The step that makes code public", 1)[0]
        assert all(token in security for token in ("Orc-Example", "NOTE", "severity", "file:line", "owning zone"))
        assert not re.search(r"sends it to the coordinator .* as a FIX-FORWARD request", review_text, re.I)
        assert "land-verdict fail --failure" in text
    orc = shared_files.read_text(seat_role_team.home / "roles" / "orc.md")
    direction = orc.split("## Your job", 1)[1].split("\n## ", 1)[0]
    assert re.search(r"\bdismiss\w*[^.\n]{0,120}\breason\b|\breason\b[^.\n]{0,120}\bdismiss\w*", direction, re.I)
    assert re.search(r"\bdefer\w*[^.\n]{0,120}\badvis\w*|\badvis\w*[^.\n]{0,120}\bdefer\w*", direction, re.I)
    assert re.search(r"\b(?:combin\w*|consolidat\w*)[^.\n]{0,120}\badvis\w*|\badvis\w*[^.\n]{0,120}\b(?:combin\w*|consolidat\w*)", direction, re.I)
    assert re.search(r"\bauthori[sz]\w*[^.\n]{0,120}(?:finding\s+ids?\b|<(?:finding\s+)?ids?>)|(?:finding\s+ids?\b|<(?:finding\s+)?ids?>)[^.\n]{0,120}\bauthori[sz]\w*", direction, re.I)
    assert "milestone work first" in direction.casefold()
    if landing and role == "kong" and not prefix:
        landing_bullet = next(line for line in orc.splitlines() if line.startswith("- Work lands"))
        assert "advisory for Designer-Q" in landing_bullet
        assert "FIX-FORWARD request" not in landing_bullet
        note = runtime_session.common_values(seat_role_team)["landing_note"]
        approval_note = note.split("Each zone's work goes up as one squash, ", 1)[1].split("Only the landing script", 1)[0]
        promotion = runtime_session.landing_promotion_v55(seat_role_team).split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        if approval == "scripted" or review == "fix-forward":
            assert "advisory for the designer" in approval_note
            assert "advisory for the designer" in promotion
            assert "FIX-FORWARD request" not in approval_note
            assert "FIX-FORWARD request" not in promotion
        else:
            assert "findings go back" in approval_note
            assert "findings come back" in promotion
            assert "advisory for the designer" not in approval_note
            assert "advisory for the designer" not in promotion


@pytest.mark.parametrize("key,codex", [
    pytest.param("orc", True, id="orc-codex"),
    pytest.param("Reviewer", True, id="assistant-codex"),
    pytest.param("runtime", True, id="lane-codex"),
    pytest.param("Docs", False, id="assistant-claude"),
])
def test_render_roles_codex_helper_wiring(init_git_team, key, codex):
    _, _, make = init_git_team
    session, team = make(extra=(
        'orc_harness = "codex"\norc_name = "Orc-Display"\nmirror_remote = "none"\n'
        '[[assistants]]\nname = "Reviewer"\nrole = "kong"\ntier = "design"\nharness = "codex"\n'
        '[[assistants]]\nname = "Docs"\nagent = "docs"\ntier = "design"\nharness = "claude_code"\n'
    ))
    team.m["lanes"][0]["harness"] = "codex"
    lane = {"path": "runtime", "role": "owner", "job": "", "guide": "runtime/AGENTS.md"}
    session.render_roles(team, {"lanes": {"runtime": lane}})
    text = (team.home / "roles" / f"{key}.md").read_text()
    assert text.count("\n## Cold-start recovery\n") == 1
    recovery = text.split("\n## Cold-start recovery\n", 1)[1].split("\n## ", 1)[0]
    assert recovery.count(str(team.ledger(key) / "reports" / "handoff.md")) == 1
    for number, tokens in ((1, ("role", "handoff")), (2, ("moot", "journal")), (3, ("transcript",))):
        step = next(line.lower() for line in recovery.splitlines() if line.startswith(f"{number}. "))
        assert all(token in step for token in tokens)
    assert all(token in recovery.lower() for token in ("mail", "hold"))
    command = f"codeteam2 helper {key} <agent> <prompt>"
    assert (command in text) is codex
    if codex:
        assert "spawn_agent" in text
        assert "codeteam2 helper Orc-Display" not in text
