# Over 150 lines: this is the folder's one setup file (small-files rules 3 and 4).
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture(scope="module")
def tool_environment(tmp_path_factory):
    root = tmp_path_factory.mktemp("tool-versions")
    checkout = root / "checkout"
    session = checkout / "bin" / "land_v55" / "session"
    session.mkdir(parents=True)
    source = Path(__file__).resolve().parents[4] / "bin"
    (checkout / "share").mkdir()
    shutil.copy2(source.parent / "share" / "codeteam_find_tool.py", checkout / "share")
    shutil.copy2(source / "codeteam-check-team", checkout / "bin")
    shutil.copy2(source / "land_v55" / "session" / "_tool_load.py", session)
    shutil.copytree(source / "land_v55" / "session" / "check_team", session / "check_team",
                    ignore=shutil.ignore_patterns("__pycache__"))

    home = root / "home"
    teams = checkout / "teams"
    decoys = home / "devlop" / "codeteam" / "teams"
    teams.mkdir()
    decoys.mkdir(parents=True)
    git = shutil.which("git")
    for team, tags in {
        "tessera": ("keep/v54/x", "keep/v54/y"),
        "tao": ("v0.2.0", "v0.3.0", "v0.10.0"),
        "wuji": ("v0.1.0", "v0.2.0"),
        "jin": ("v0.1.0",),
        "decoy-wuji": ("v9.9.9",),
    }.items():
        repo = root / team
        repo.mkdir()
        subprocess.run([git, "init", "-q", str(repo)], check=True)
        subprocess.run(
            [git, "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "initial"],
            check=True,
        )
        for tag in tags:
            subprocess.run([git, "-C", str(repo), "tag", tag], check=True)
        if team != "decoy-wuji":
            tool = {"tessera": "ts", "tao": "cctao", "wuji": "ccwuji", "jin": "ccjin"}[team]
            (teams / f"{team}.toml").write_text(f"repo = {json.dumps(str(repo))}\ntools = [\"{tool}\"]\n")
            decoy_repo = root / "decoy-wuji" if team == "wuji" else repo
            (decoys / f"{team}.toml").write_text(f"repo = {json.dumps(str(decoy_repo))}\ntools = [\"{tool}\"]\n")

    (teams / "broken.toml").write_text("this is not valid TOML\n")
    (teams / "badtools.toml").write_text(f'repo = {json.dumps(str(root / "jin"))}\ntools = "ts"\n')
    (teams / "vcslib.toml").write_text(f'repo = {json.dumps(str(root / "jin"))}\n')
    for team in ("dup-a", "dup-b"):
        (teams / f"{team}.toml").write_text(f'repo = {json.dumps(str(root / "jin"))}\ntools = ["ccdup"]\n')

    for name in ("no-version", "not-installed", "version-read"):
        tools = root / name
        tools.mkdir()
        (tools / "git").symlink_to(git)
        versions = {
            "cctao": "cctao 0.3.0 (unknown)",
            "ccwuji": "ccwuji 0.2.0 9e9496af9d49",
            "ts": "0.1.0 (df520cedd765)",
        }
        if name == "no-version":
            versions["ccjin"] = "ccjin: no such flag"
        if name == "version-read":
            versions["ccjin"] = "ccjin 0.1.0"
        for cmd, version in versions.items():
            script = tools / cmd
            script.write_text(f"#!/bin/sh\necho '{version}'\n")
            script.chmod(0o755)
    return checkout, home, root


@pytest.fixture
def tool_module(tool_environment, request, monkeypatch, tmp_path):
    checkout, home, root = tool_environment
    scenario = request.param
    tools = root / ("not-installed" if scenario in ("local-bin", "no-home") else scenario)
    if scenario == "local-bin":
        home = tmp_path / "home"
        local_bin = home / ".local" / "bin"
        local_bin.mkdir(parents=True)
        ccjin = local_bin / "ccjin"
        ccjin.write_text("#!/bin/sh\necho 'ccjin 0.1.0'\n")
        ccjin.chmod(0o755)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader("check_team_under_test", str(checkout / "bin" / "codeteam-check-team"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    if scenario == "no-home":
        local_bin = tmp_path / "~" / ".local" / "bin"
        local_bin.mkdir(parents=True)
        ccjin = local_bin / "ccjin"
        ccjin.write_text("#!/bin/sh\n: > marker\necho 'ccjin 0.1.0'\n")
        ccjin.chmod(0o755)
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("HOME")
        monkeypatch.setattr(pwd, "getpwuid", Mock(side_effect=KeyError))
    return module, root / "decoy-wuji", home / ".local" / "bin", tmp_path / "marker"


@pytest.fixture
def type_all_module(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(sys, "path", list(sys.path))
    loader = importlib.machinery.SourceFileLoader(
        "codeteam_type_all", str(Path(__file__).resolve().parents[4] / "bin" / "codeteam-type-all")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def type_all_run(type_all_module, monkeypatch, tmp_path):
    """run(statuses, screens, state, extra_argv, command, identity=None, identity_error=None): codeteam-type-all's
    main() over one team with one session, the agent's statuses and screens read in turn on each pass; herdr's
    agent_identity returns `identity`, or raises `identity_error`. Asserts the team's save_state is never called;
    returns the herdr Mock once main() exits."""
    def run(statuses, screens, state, extra_argv, command, identity=None, identity_error=None):
        (tmp_path / "teams").mkdir()
        (tmp_path / "teams" / "t1.toml").write_text("")
        team_dir = tmp_path / "team"
        team_dir.mkdir()
        (team_dir / "up").touch()
        session = SimpleNamespace(key="session-1", display="session-1", agent="agent-1")
        team = SimpleNamespace(dir=team_dir, halted=lambda: False, product="t1",
                               sessions=lambda: [session], load_state=lambda: state, save_state=Mock())
        herdr = Mock()
        herdr.agent_identity.return_value = identity
        herdr.agent_identity.side_effect = identity_error
        status_iter, screen_iter = iter(statuses), iter(screens)
        runtime = SimpleNamespace(
            workspace=lambda create=False: True,
            observe=lambda ws: {session.key: (next(status_iter),)},
            between_turns=lambda *args: False,
            screen=lambda s: next(screen_iter),
            herdr=herdr,
        )
        monkeypatch.setattr(type_all_module, "HOME", tmp_path)
        monkeypatch.setattr(type_all_module, "Team", lambda path: team)
        def make_runtime(t, log):
            runtime.log = log
            return runtime
        monkeypatch.setattr(type_all_module, "Runtime", make_runtime)
        monkeypatch.setattr(type_all_module.time, "sleep", lambda seconds: None)
        monkeypatch.setattr(sys, "argv", ["codeteam-type-all", "--teams", "t1", *extra_argv, command])
        with pytest.raises(SystemExit):
            type_all_module.main()
        team.save_state.assert_not_called()
        return herdr
    return run


@pytest.fixture
def continue_run(tmp_path, monkeypatch):
    """run(record, identity, identity_error=False, has_session=True): codeteam-continue's main() once, over one team
    "t1" whose session "lane" has state `record` (None as its session when has_session is false), and one herdr agent
    "t1-lane", idle, with "Connection lost mid-response" last on its screen; herdr's agent_identity returns `identity`
    or, with identity_error, raises. Returns (the herdr Mock, the continue state as read back, the log text)."""
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(sys, "path", list(sys.path))
    loader = importlib.machinery.SourceFileLoader(
        "codeteam_continue", str(Path(__file__).resolve().parents[4] / "bin" / "codeteam-continue")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    monkeypatch.setattr(module, "HOME", tmp_path)
    monkeypatch.setattr(module, "STATE", tmp_path / "run" / "continue-state.json")
    monkeypatch.setattr(module, "LOG", tmp_path / "scratchpad" / "continue.log")
    (tmp_path / "teams").mkdir()
    (tmp_path / "teams" / "t1.toml").write_text(
        f'product = "t1"\nworktree_root = "{tmp_path / "root"}"\n'
    )
    team_dir = tmp_path / "root" / "team"
    team_dir.mkdir(parents=True)
    herdr = Mock()
    herdr.agents.return_value = [{"name": "t1-lane", "agent_status": "idle", "completion_seq": 1}]
    herdr.agent_screen.return_value = (
        "API Error: Connection lost mid-response. The response above may be incomplete.\n"
        "────────────────────────────────────────\n❯ \n────────────────────────────────────────\n"
    )
    monkeypatch.setattr(module, "Herdr", lambda session: herdr)

    def run(record, identity, identity_error=False, has_session=True):
        session = SimpleNamespace(key="lane", display="t1-lane", agent="t1-lane") if has_session else None
        team = SimpleNamespace(product="t1", dir=team_dir, session=lambda name: session,
                               load_state=lambda: {"lane": record})
        monkeypatch.setattr(module, "Team", lambda manifest: team, raising=False)
        herdr.agent_identity.return_value = identity
        if identity_error:
            herdr.agent_identity.side_effect = module.HerdrError("identity-error", "identity unavailable")
        module.main()
        state = json.loads(module.STATE.read_text()) if module.STATE.exists() else {}
        log = module.LOG.read_text() if module.LOG.exists() else ""
        return herdr, state, log
    return run


@pytest.fixture
def fake_preflight_codegraph(tmp_path, monkeypatch):
    """install(answers): put a fake `codegraph` program first on PATH, one real process per call answering from
    `answers`; returns its concurrency state file ("active peak")."""
    def install(answers):
        table = tmp_path / "answers.json"
        table.write_text(json.dumps(answers))
        state = tmp_path / "concurrency"
        state.write_text("0 0")
        executable = tmp_path / "codegraph"
        executable.write_text(f'''#!{sys.executable} -IS
import fcntl, json, os, sys

def count(delta):
    with open(os.environ["POOL_STATE"], "r+") as state:
        fcntl.flock(state, fcntl.LOCK_EX)
        active, peak = map(int, state.read().split())
        active += delta
        peak = max(peak, active)
        state.seek(0)
        state.write(f"{{active}} {{peak}}")
        state.truncate()
        fcntl.flock(state, fcntl.LOCK_UN)

count(1)
try:
    with open(os.environ["POOL_ANSWERS"]) as table:
        code, out, err = json.load(table)[json.dumps(sys.argv[1:])]
    sys.stdout.write(out)
    sys.stderr.write(err)
finally:
    count(-1)
sys.exit(code)
''')
        executable.chmod(0o755)
        monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ.get("PATH", ""))
        monkeypatch.setenv("POOL_ANSWERS", str(table))
        monkeypatch.setenv("POOL_STATE", str(state))
        return state
    return install
