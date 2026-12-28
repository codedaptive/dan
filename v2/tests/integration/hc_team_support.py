import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

import codeteam2.program as program
from dan.adapters.hc_core import HcServer
from dan.adapters.terminals import SocketTerminals
from dan.contracts.program import status_agent
from dan.contracts.program.hc_session_guard import hc_session_guard
from dan.model.errors import TerminalError


@pytest.fixture
def hc_team(case, tmp_path, monkeypatch, bounded, stand_in_prompt):
    scratch = Path(tempfile.mkdtemp(prefix="dan-hc-", dir="/tmp"))
    product = "test" + uuid4().hex[:12]
    session = "dan-" + product
    binary = Path(__file__).resolve().parents[2] / "bin" / "codeteam2"
    hc = shutil.which("hc") or str(Path.home() / ".local/bin/hc")
    no_app = tmp_path / "no-herdr-app"
    no_app.mkdir()
    (no_app / "herdr-app").write_text("#!/bin/sh\nexit 1\n")
    (no_app / "herdr-app").chmod(0o755)
    path = os.pathsep.join([str(no_app), str(Path.home() / ".local/bin"), os.environ.get("PATH", "")])
    env = {key: os.environ.get(key, "") for key in ("USER", "LOGNAME", "LANG")}
    env.update(PATH=path, SHELL="/bin/sh", HOME=str(scratch / "home"), TMPDIR=str(scratch))
    for name, folder in (("HOME", "home"), ("XDG_RUNTIME_DIR", "run"), ("XDG_STATE_HOME", "state"),
                         ("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data"), ("XDG_CACHE_HOME", "cache")):
        (scratch / folder).mkdir()
        env[name] = str(scratch / folder)
    env["CODETEAM_CLAUDE_JSON"] = str(scratch / "claude.json")
    agent = tmp_path / "stubborn-agent"
    agent.write_text(
        "#!/usr/bin/env python3\n"
        "import os, signal, sys, tty\n"
        "signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
        "tty.setcbreak(sys.stdin.fileno())\n"
        "print('ready', flush=True)\n"
        "print('\\x1b]7501;state=working:app=dan-test\\x1b\\\\', end='', flush=True)\n"
        "print('\\x1b]7501;state=done:app=dan-test\\x1b\\\\', end='', flush=True)\n"
        "while os.read(sys.stdin.fileno(), 4096):\n"
        "    pass\n"
    )
    agent.chmod(0o755)
    env["CODETEAM_CLAUDE_BIN"] = str(agent if case == "halt" else Path(status_agent.__file__).resolve())
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    program.loop_session.cache_clear()
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f"product = {json.dumps(product)}\nrepo = {json.dumps(str(repo))}\n"
        f"worktree_root = {json.dumps(str(tmp_path / 'team'))}\n"
        'repo_name = "scratch"\nbase = "main"\nmodel = "claude-opus-5-5"\n'
        '[v2]\npoll_s = 1\n'
    )
    team = program.open_team(manifest)
    team.ports.seats.session.team_file.write_text('{"lanes": {}}')
    seats = [seat for seat in team.sessions() if seat.kind == "staff"]
    core = HcServer(hc, env, {})
    terminals = SocketTerminals.for_session(session, env)
    labels = {"dan.team": product}

    def command(verb, *options):
        result = subprocess.run([str(binary), verb, str(manifest), *options], env=env,
                                capture_output=True, text=True, timeout=90)
        assert result.returncode == 0, (result.stdout, result.stderr)
        return result.stdout + result.stderr

    def live():
        return [terminal for terminal in terminals.list(labels=labels) if terminal.state == "live"]

    def wait_for(predicate):
        def poll():
            while not predicate():
                time.sleep(0.05)
        bounded(case, poll, seconds=15)

    def started():
        rows = live()
        return all(any(t.labels.get("dan.seat") == seat.agent for t in rows) for seat in seats) and any(
            t.labels.get("dan.seat") == "loop" for t in rows)

    try:
        yield SimpleNamespace(team=team, seats=seats, core=core, session=session, terminals=terminals,
                              command=command, live=live, wait_for=wait_for, started=started,
                              stand_in_prompt=stand_in_prompt, tmp_path=tmp_path)
    finally:
        try:
            hc_session_guard({"HC_SESSION": session})
            try:
                for terminal in bounded("cleanup list", live, seconds=10):
                    bounded("cleanup kill", lambda: terminals.kill(terminal.address), seconds=10)
            except TerminalError as error:
                if error.kind != "core_unreachable":
                    raise
            finally:
                core.stop(session)
        finally:
            program.loop_session.cache_clear()
            shutil.rmtree(scratch)
