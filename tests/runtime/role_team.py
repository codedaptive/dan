"""Team fixtures for runtime role rendering."""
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
            m={"land": {"enabled": True}},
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
        )

    return SimpleNamespace(cl=runtime_session, team=team)


@pytest.fixture
def render_team(lab_roles):
    assistants = {
        name: {"role": name} for name in
        ("backporter", "designer", "kong", "model-coordinator", "nagatha", "perkins", "unknown")
    }
    assistants["docs"] = {"agent": "docs"}
    assistants["director"] = {"agent": "director"}

    def build(land):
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
        return t

    return build


def render_all_role_templates(runtime_session, shared_files, render_team, monkeypatch, lab, land, selected):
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
    lanes = {
        name: {"role": name, "path": name, "job": "", "guide": "guide"}
        for name in ("zone", "owner", "verifier")
    }
    for other_land, other_selected in [({}, "all"),
                                       ({"enabled": True, "approval": "kong"}, "zone"),
                                       ({"enabled": True, "approval": "scripted"}, "none")]:
        if other_selected == selected:
            continue
        other = render_team(other_land)
        other.lab = lab
        other_lanes = lanes if other_selected == "all" else {"zone": lanes["zone"]} if other_selected == "zone" else {}
        runtime_session.render_roles(other, {"lanes": other_lanes})
    selected_lanes = lanes if selected == "all" else {"zone": lanes["zone"]} if selected == "zone" else {}
    t = render_team(land)
    t.lab = lab
    t.tier_of = lambda name: "design" if name in ("orc", "model-coordinator") else None
    t.display = lambda name: name
    runtime_session.render_roles(t, {"lanes": selected_lanes})
    return t, templates, seen, selected_lanes
