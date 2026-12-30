# codechi:test zit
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
    assert ("FIX-FORWARD" in values["zone_kong_review"]) == (mode == "fix-forward")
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


@pytest.mark.parametrize("name,role,landing,approval,review,session,interface,prefix", [
    pytest.param("Kong", "kong", True, "kong", "fix-forward", True, "fix-forward", None, id="kong-v55"),
    pytest.param("Kong", "kong", True, "kong", None, True, "send-back", None, id="kong-v55-send-back"),
    pytest.param("Kong", "kong", True, "scripted", None, True, "scripted", None, id="kong-v55-scripted"),
    pytest.param("Nagatha", "nagatha", True, "kong", None, True, None, None, id="nagatha-v55"),
    pytest.param("Perkins", "perkins", True, "kong", None, True, None, None, id="perkins-land"),
    pytest.param("Kong", "kong", False, "kong", None, False, "v1", None, id="kong-v1"),
    pytest.param("Nagatha", "nagatha", False, "kong", None, False, None, None, id="nagatha-v1"),
    pytest.param("Kong", "kong", True, "kong", None, True, None, "DAN_", id="kong-v55-prefixed"),
    pytest.param("Backporter", "backporter", True, "kong", None, False, None, None, id="backporter"),
    pytest.param("Helper", "generic", True, "kong", None, False, None, None, id="generic-assistant"),
])
def test_render_assistant_roles(runtime_session, seat_role_team, shared_files, monkeypatch, name, role, landing, approval, review, session, interface, prefix):
    root = Path(__file__).resolve().parents[3] / "roles"
    shared_files.ensure_folder(runtime_session.ROLES_DIR / "assistants")
    shared_files.write_text(runtime_session.ROLES_DIR / "orchestrator.md", (root / "orchestrator.md").read_text())
    shared_files.write_text(runtime_session.ROLES_DIR / "assistant.md", (root / "assistant.md").read_text())
    for template in (root / "assistants").glob("*.md"):
        shared_files.write_text(runtime_session.ROLES_DIR / "assistants" / template.name, template.read_text())
    seat_role_team.m["land"].update(enabled=landing, approval=approval)
    if review is not None:
        seat_role_team.m["review"] = review
    seat_role_team.mirror_remote = "none"
    seat_role_team.assistants = {name: {"role": role}}
    if role == "backporter":
        seat_role_team.m["tool_owner"] = True
    seat_role_team.staff = lambda: ["orc", name]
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
    if not landing and role == "kong":
        assert "the same for `promote`" not in text
    if not landing and role == "nagatha":
        assert "promote <feature>" not in text
        assert "{{promote}}" not in text
    assert "{{" not in text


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
