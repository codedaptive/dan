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
            backup=False,
            mirror_remote="",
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
