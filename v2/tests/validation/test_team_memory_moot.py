# codechi:test validation
import io
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

import pytest

import codeteam2.program as program
import dan.program.team_memory as memory_program
from codeteam2.cli import main
from codeteam2.machine import machine
from dan.adapters.net import HttpNet
from dan.contracts.validation.bound_net import BoundNet
from dan.contracts.validation.moot_server import moot_server  # noqa: F401
from dan.contracts.validation.moot_url import moot_url  # noqa: F401
from dan.contracts.validation.scratch_env import scratch_env
from dan.fakes.clock import FakeClock


@pytest.fixture(scope="module", autouse=True)
def isolated_memory_env(tmp_path_factory):
    root = tmp_path_factory.mktemp("memory-moot").resolve()
    values = scratch_env(root)
    with pytest.MonkeyPatch.context() as env:
        for key in os.environ.keys() - values.keys():
            env.delenv(key)
        for key, value in values.items():
            env.setenv(key, value)
        env.setenv("CODETEAM_CLAUDE_JSON", str(root / "claude.json"))
        env.setenv("CODETEAM_SESSION", "orc")
        yield root


@pytest.mark.parametrize("steps", [
    pytest.param([
        ("orc", "handoff body", ["handoff"], None),
        ("orc", None, ["handoff", "--read"], "handoff body\n"),
    ], id="handoff-own"),
    pytest.param([
        ("orc", "other seat body", ["handoff"], None),
        ("alpha", None, ["handoff", "--read", "orc"], "other seat body\n"),
    ], id="handoff-other"),
    pytest.param([
        ("orc", None, ["decide", "scope", "chosen", "--by", "reviewer"], None),
        ("orc", None, ["decisions"], "- scope | 2026-01-01 | reviewer | chosen\n"),
    ], id="decide-by"),
    pytest.param([
        ("orc", None, ["decide", "scope", "first choice"], None),
        ("orc", None, ["decide", "scope", "second choice"], None),
        ("orc", None, ["decide", "budget", "other choice"], None),
        ("orc", None, ["decisions", "budget"], "- budget | 2026-01-01 | orc | other choice\n"),
        ("orc", None, ["decisions", "scope", "--replaced"],
         "- scope | 2026-01-01 | orc | second choice\n"
         "- scope | 2026-01-01 | orc | first choice | replaced 2026-01-01\n"),
        ("orc", None, ["decisions", "scope"], "- scope | 2026-01-01 | orc | second choice\n"),
    ], id="decisions-replaced"),
    pytest.param([
        ("orc", None, ["milestone-status", "on track"], None),
        ("orc", None, ["milestone-status"], "2026-01-01\non track\n"),
    ], id="milestone-status"),
])
def test_team_memory_moot(steps, isolated_memory_env, moot_server, moot_url, monkeypatch, capsys):
    parsed = urlsplit(moot_url)
    assert parsed.hostname == "127.0.0.1" and parsed.port != 4242
    assert not any(key.startswith("MOOT") or "ESTATE" in key for key in os.environ)
    for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME",
                "CFFIXED_USER_HOME", "CODETEAM_CLAUDE_JSON"):
        assert Path(os.environ[key]).resolve().is_relative_to(isolated_memory_env)
    assert Path.home().resolve().is_relative_to(isolated_memory_env)
    assert (Path.home() / ".claude/plugins/installed_plugins.json").resolve().is_relative_to(isolated_memory_env)
    calls = []

    class RecordingNet(HttpNet):
        def _request(self, method, url, body, timeout, headers):
            calls.append(url)
            return super()._request(method, url, body, timeout, headers)

    monkeypatch.setattr(memory_program, "HttpNet", lambda: BoundNet(moot_server, RecordingNet()))
    monkeypatch.setattr(machine, "clock", FakeClock(1_767_225_600))
    monkeypatch.setattr(program, "open_runtime", lambda *args, **kwargs: SimpleNamespace())
    root = isolated_memory_env / uuid4().hex
    root.mkdir()
    repo = root / "repo"
    repo.mkdir()
    manifest = root / "team.toml"
    product = "team" + uuid4().hex
    catalog = root / "catalog"
    policy = catalog / "products" / product / "memory-access.toml"
    machine_toml = Path.home() / ".codeteam/machine.toml"
    assert catalog.resolve().is_relative_to(isolated_memory_env)
    assert machine_toml.resolve().is_relative_to(isolated_memory_env)
    policy.parent.mkdir(parents=True)
    policy.write_text('[memory-access.zone-coordinator]\nrepo = "read-write"\n'
                      'central = "read-write"\nhandoff = "team"\n')
    machine_toml.parent.mkdir(parents=True, exist_ok=True)
    machine_toml.write_text(f'[memory.policy]\ncatalog = {json.dumps(str(catalog))}\n')
    manifest.write_text(f'product = "{product}"\nrepo = {json.dumps(str(repo))}\n'
                        f'worktree_root = {json.dumps(str(root / "team"))}\n'
                        f'repo_name = "{product}"\nbase = "main"\norc_agent = "zone-coordinator"\n'
                        f'[memory]\nbackend = "moot"\nrepo_url = {json.dumps(moot_server.url)}\n'
                        '[[lanes]]\nname = "alpha"\nagent = "zone-coordinator"\npath = "."\n')
    program.loop_session.cache_clear()
    try:
        team = program.open_team(manifest)
        assert team.home.resolve().is_relative_to(isolated_memory_env)
        assert (team.home / "ledger/memory-backend").resolve().is_relative_to(isolated_memory_env)
        team.ports.seats.session.team_file.write_text('{"lanes": {"alpha": {"path": "."}}}')
        for seat, stdin, args, expected in steps:
            monkeypatch.setenv("CODETEAM_SESSION", seat)
            monkeypatch.setattr(sys, "stdin", io.StringIO(stdin or ""))
            before = len(calls)
            main([args[0], str(manifest), *args[1:]])
            output = capsys.readouterr().out
            if expected is not None:
                assert output == expected
            assert len(calls) > before
        assert calls and all(url == moot_server.url and urlsplit(url).port != 4242 for url in calls)
        assert not (team.home / "ledger/memory-backend").exists()
    finally:
        program.loop_session.cache_clear()
