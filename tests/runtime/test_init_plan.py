# codechi:test zut
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("land,verbs", [
    ({"enabled": True, "v55": True}, ["ensure-ccwuji", "install-hook", "alpha-install", "service install"]),
    ({"enabled": True}, ["ensure-ccwuji", "install-hook", "alpha-install", "service install"]),
    (None, []),
], ids=["v55", "v55-absent", "absent"])
@pytest.mark.parametrize("new", [True, False], ids=["new", "existing"])
@pytest.mark.parametrize("case", ["source", "no-bundle", "bundle"])
def test_init_plan(land, verbs, new, case, tmp_path, shared_files):
    session = SimpleNamespace(TOOL_DIR=tmp_path / "tools")
    if case != "no-bundle":
        shared_files.ensure_folder(session.TOOL_DIR / "agents-bundle")
    from dan.runtime.init.plan import init_plan
    session.ports = SimpleNamespace(files=shared_files, checkout=session.TOOL_DIR)
    designer = tmp_path / "designer"
    t = SimpleNamespace(m={"land": land} if land else {}, manifest=tmp_path / "team.toml",
                        root=tmp_path / "root", repo=tmp_path / "repo", home=tmp_path / "home",
                        claude_source=tmp_path / "source" if case == "source" else None,
                        assistants={"designer": {"role": "designer"}}, managed=lambda n: False,
                        assistant_home=lambda n: designer)
    agent_line = (f"  would install the agents from {session.TOOL_DIR / 'agents-bundle'} (no claude_source)"
                  if case == "bundle" else f"  would run generate.py team --install {t.root}")
    assert init_plan(session, t, new) == [
        "  would check the hand steps: mission, repo and gh, ~/.claude settings",
        agent_line,
        f"  would make the designer's home {designer}",
        *(f"  would run {session.TOOL_DIR / 'bin/codeteam-land'} {t.manifest} {verb}" for verb in verbs),
        f"  would add {t.manifest} to the herdr plugin's teams.toml",
        *([f"  would write {t.home / 'HALTED'}"] if new else []),
        f"  would run codeteam-check-team {t.manifest}",
    ]
