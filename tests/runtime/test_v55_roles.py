# codechi:test zit
import re
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def lab_roles(runtime_session):
    def team(lab):
        return SimpleNamespace(
            manifest="example.toml",
            lab=lab,
            base="main",
            integration="integration",
            m={"land": {"enabled": True, "v55": False}},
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
            backup=False,
            mirror_remote="",
        )

    return SimpleNamespace(cl=runtime_session, team=team)


@pytest.mark.parametrize("lab,branches,extra,absent", [
    (True, ("`main`",), "codeteam-land example.toml validate-run", ("Stage 7", "`integration`", "`landing`", "migrate-v54")),
    (False, ("`main`", "`integration`", "`landing`"), "codeteam-land example.toml migrate-v54", ()),
])
def test_landing_promotion_action_fields(lab, branches, extra, absent, lab_roles):
    text = lab_roles.cl.landing_promotion(lab_roles.team(lab))
    assert all(branch in text for branch in branches)
    assert extra in text and all(token not in text for token in absent)
    assert "codeteam-land example.toml wo-cut orc <name>" in text
    assert "codeteam-land example.toml land <name>" in text
    if not lab:
        assert "Stage 7" in text


@pytest.mark.parametrize("lab,branch,phase", [(True, "`main`", "Stage 4"), (False, "landing", "Stage 7")])
def test_orchestrator_bullets_action_fields(lab, branch, phase, lab_roles):
    text = lab_roles.cl.land_orc_bullets(lab_roles.team(lab))
    assert branch in text and phase in text
    if lab:
        assert "codeteam-land example.toml wo-pull <wo>" in text and "Stage 7" not in text


@pytest.mark.parametrize("lab,branch", [(True, "`main`"), (False, "`integration`")])
def test_lane_folder_paths_and_branch(lab, branch, lab_roles):
    text = lab_roles.cl.folders_section(lab_roles.team(lab), {"lanes": {"alpha": {}}}, "alpha")
    assert all(token in text for token in (branch, "team/wo/alpha", "ledgers/alpha/reports/archive"))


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
    t = SimpleNamespace(m={"land": {"v55": True, "enabled": True, "approval": "scripted" if scripted else "kong"}})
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
    t.m["land"].update(v55=True, approval=approval)
    t.m["review"] = review
    text = lab_roles.cl.land_role_values(t)["zone_kong_review"]
    assert "landing tool files each `FIX-FORWARD:` line of the squash message at publish" in text
    assert "one line each, at column 0" in text
    assert "`FIX-FORWARD: <file:line> sev <1-3> (<zone>) <kind>: <what>`" in text
    assert "spec, architecture, boundary, layer, security, test, comment, convention or other" in text
    assert ("Kong" in text) == (approval == "kong")
    assert "send-back" not in text and "in his approval" not in text


def test_all_role_templates_render_without_placeholders(runtime_session, shared_files, lab_roles, monkeypatch):
    roles = Path(__file__).resolve().parents[2] / "roles"
    templates = {runtime_session.ROLES_DIR / path.relative_to(roles) for path in roles.rglob("*.md")}
    for path in templates:
        shared_files.ensure_folder(path.parent)
        shared_files.write_text(path, (roles / path.relative_to(runtime_session.ROLES_DIR)).read_text())

    read = shared_files.read_text
    seen = set()

    def track(path, **kwargs):
        seen.add(Path(path))
        return read(path, **kwargs)

    monkeypatch.setattr(shared_files, "read_text", track)
    assistants = {
        name: {"role": name} for name in
        ("backporter", "designer", "kong", "model-coordinator", "nagatha", "perkins", "unknown")
    }
    assistants["docs"] = {"agent": "docs"}
    lanes = {
        name: {"role": name, "path": name, "job": "", "guide": "guide"}
        for name in ("zone", "owner", "verifier")
    }
    for land, selected_lanes in [({}, lanes),
                                 ({"enabled": True, "v55": True, "approval": "kong"}, {"zone": lanes["zone"]}),
                                 ({"enabled": True, "v55": True, "approval": "scripted"}, {}),
                                 ({"enabled": True, "v55": False}, {})]:
        t = lab_roles.team(False)
        t.m = {"land": land}
        t.assistants, t.links, t.lane_specs = assistants, [], []
        t.batch, t.local_only, t.prefix, t.repo_name = 0, False, "lane/", "repo"
        t.staff = lambda: ["orc", *assistants]
        t.tier_of = lambda name: "design" if name == "orc" else None
        t.tiers = lambda: []
        t.tier_wt = lambda tier: t.repo
        t.tier_branch = lambda tier: t.base
        t.managed = lambda name: False
        t.assistant_home = lambda name: t.home / name
        t.assistant_cwd = lambda name: t.home / name
        t.assistant_links = lambda name: []
        t.lane_dir = lambda name: t.root / "workcrews" / name
        t.lane_channel = lambda name: t.root / "channels" / name
        t.lane_class_of = lambda name: ("", "", "coder")
        t.unit_wt = lambda name, feature: t.root / "unit" / name / feature
        runtime_session.render_roles(t, {"lanes": selected_lanes})
        for path in shared_files.glob(t.home / "roles", "*.md"):
            assert not re.findall(r"\{\{\w+\}\}", read(path)), str(path)
    assert templates <= seen, sorted(templates - seen)
