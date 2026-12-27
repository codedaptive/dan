from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def seat_role_team(tmp_path):
    root = tmp_path / "seat-team"
    ns = SimpleNamespace(
        m={"land": {"enabled": True, "v55": True}, "seats": {"reviewer": "Rev-Q", "lander": "Land-Q"}},
        home=root, root=root, repo=root / "repo", manifest=root / "team.toml", team_file=root / "team.json",
        product="example", title="Example", base="main", integration="integration", exchange="exchange",
        general=root / "general", lab=False, builder="", guard="", guard_per="land", target="main",
        backup=False, mirror_remote="", batch=0, local_only=False, assistants={}, links=[], session_links={}, lane_specs=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, scratchpad=lambda name: root / "scratch" / name,
        spec_authors=lambda: [], designers=lambda: [], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root / "assistant", assistant_home=lambda name: root / "assistant",
        assistant_links=lambda name: [], tier_of=lambda name: "design" if name == "orc" else None,
        tier_wt=lambda tier: root / "missing-tier", tier_branch=lambda tier: "main",
        tier_dir=lambda tier: root / tier, tiers=lambda: [], managed=lambda name: True,
        display=lambda name: name, staff=lambda: ["orc", "Docs"],
    )
    ns.lane_exchange = lambda: None if ns.lab else ns.ex_wt()
    return ns


@pytest.fixture
def seat_role_render(runtime_session, seat_role_team, shared_files):
    root = Path(__file__).resolve().parents[2] / "roles"
    shared_files.ensure_folder(runtime_session.ROLES_DIR)
    for name in ("orchestrator.md", "docs.md"):
        shared_files.write_text(runtime_session.ROLES_DIR / name, (root / name).read_text())

    def render(name):
        seat_role_team.assistants = {"Docs": {"agent": "docs"}}
        runtime_session.render_roles(seat_role_team, {"lanes": {}})
        return shared_files.read_text(seat_role_team.home / "roles" / name)

    return render
