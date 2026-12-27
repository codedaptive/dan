# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.mark.parametrize("land,verbs", [
    ({"enabled": True}, ["ensure-ccwuji", "install-hook", "alpha-install", "service install"]),
    (None, []),
], ids=["landing", "absent"])
@pytest.mark.parametrize("new", [True, False], ids=["new", "existing"])
@pytest.mark.parametrize("case", ["source", "no-bundle", "bundle"])
@pytest.mark.parametrize("branch", ["main", ""], ids=["attached", "detached"])
def test_init_plan(land, verbs, new, case, branch, tmp_path, shared_files):
    session = SimpleNamespace(TOOL_DIR=tmp_path / "tools")
    if case != "no-bundle":
        shared_files.ensure_folder(session.TOOL_DIR / "agents-bundle")
    from dan.runtime.init.plan import init_plan
    proc = FakeProc(shared_files.clock)
    proc.programs["git"] = lambda job: (0, Result(int(not branch), branch.encode()))
    session.ports = SimpleNamespace(files=shared_files, checkout=session.TOOL_DIR, proc=proc, env={},
                                    agents=Path('/agents'), home=Path('/home/user'), python='/python')
    designer = tmp_path / "designer"
    t = SimpleNamespace(m={"land": land} if land else {}, manifest=tmp_path / "team.toml",
                        root=tmp_path / "root", repo=tmp_path / "repo", home=tmp_path / "home", base="main",
                        claude_source=tmp_path / "source" if case == "source" else None,
                        assistants={"designer": {"role": "designer"}}, managed=lambda n: False,
                        assistant_home=lambda n: designer)
    agent_line = (f"  would install the agents from {session.TOOL_DIR / 'agents-bundle'} (no claude_source)"
                  if case == "bundle" else f"  would run generate.py team --install {t.root}")
    assert init_plan(session, t, new) == [
        "  would check the hand steps: mission, repo and gh, ~/.claude settings",
        *([f"  would detach {t.repo} at the tip of main"] if land and branch == "main" else []),
        agent_line,
        f"  would make the designer's home {designer}",
        *(f"  would run {session.TOOL_DIR / 'bin/codeteam-land'} {t.manifest} {verb}" for verb in verbs),
        f"  would add {t.manifest} to the herdr plugin's teams.toml",
        "  would write /agents/com.codeteam.dan.team.login.plist",
        "  would write /agents/com.codeteam.dan.team.minute.plist",
        *([f"  would write {t.home / 'HALTED'}"] if new else []),
        f"  would run codeteam-check-team {t.manifest}",
    ]
