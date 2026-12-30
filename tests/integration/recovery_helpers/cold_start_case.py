import json
import os
import tomllib
from collections.abc import Iterator
from contextlib import nullcontext
from functools import partial
from io import StringIO
from operator import attrgetter
from pathlib import Path
from types import SimpleNamespace

import pytest

from codeteam2.lazy_team_memory import LazyTeamMemory
from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.native_cli_probe import NativeCliProbe
from dan.adapters.proc import ProcAdapter
from dan.adapters.team import LegacySeats
from dan.contracts.validation.bound_net import BoundNet
from dan.contracts.validation.scratch_env import scratch_env
from dan.contracts.validation.scratch_moot import scratch_moot
from dan.ports.cli import CommandPorts
from dan.program.session import open_session, runtime_ports
from dan.program.team_memory import team_memory
from dan.program.verb_access import verb_access
from dan.team.team_compose import compose_team


def _unexpected(*args, **kwargs):
    raise AssertionError("Recovery must not contact a live team, terminal or external service")


@pytest.fixture(params=["files", "moot"])
def cold_start_case(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> Iterator[SimpleNamespace]:
    for name in tuple(os.environ):
        if name.startswith(("CODETEAM_", "HERDR_", "CT_", "GIT_", "MOOT", "XDG_")) or "ESTATE" in name:
            monkeypatch.delenv(name, raising=False)
    home, repo, tools, moot = (tmp_path / name for name in ("home", "repo", "tools", "moot"))
    for folder in (home, repo, tools, moot):
        folder.mkdir()
    for name, value in scratch_env(tmp_path).items():
        monkeypatch.setenv(name, value)
    for name, value in {
        "HOME": home, "CODETEAM_HOME": tools, "CODETEAM_SESSION": "Backporter",
        "CODETEAM_TEAM": "recovery-product", "CODETEAM_CLAUDE_JSON": home / ".claude.json",
    }.items():
        monkeypatch.setenv(name, str(value))
    monkeypatch.chdir(repo)
    catalog = tmp_path / "catalog"
    policy = catalog / "products" / "recovery-product" / "memory-access.toml"
    policy.parent.mkdir(parents=True)
    policy.write_text('[memory-access.backporter]\nrepo = "read-write"\ncentral = "none"\nhandoff = "own"\n')
    machine = home / ".codeteam" / "machine.toml"
    machine.parent.mkdir()
    machine.write_text(f'[memory.policy]\ncatalog = {json.dumps(str(catalog))}\n')
    files, clock, proc = LocalFiles(), SystemClock(), ProcAdapter()
    checkout = Path(__file__).resolve().parents[3]
    session = open_session(runtime_ports(checkout=checkout), None)

    configuration = request.param if isinstance(request.param, dict) else {"backend": request.param}
    backend = configuration["backend"]
    launch = "".join(f"{key} = {json.dumps(configuration[key])}\n"
                     for key in ("harness", "model") if key in configuration)
    with (scratch_moot(moot) if backend == "moot" else nullcontext()) as server:
        cases = []
        for name in ("recovery-a", "recovery-b"):
            root = tmp_path / name
            (root / "team").mkdir(parents=True)
            (root / "team" / "team.json").write_text('{"lanes": {}}')
            manifest = tmp_path / f"{name}.toml"
            manifest.write_text(
                'product = "recovery-product"\nbase = "main"\nrepo_name = "scratch"\n'
                + launch
                + f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root))}\n'
                '[[assistants]]\nname = "Backporter"\nagent = "backporter"\ntier = "design"\n'
                f'[v2]\nmcp = false\n[memory]\nbackend = {json.dumps(backend)}\n'
                + (f'repo_url = {json.dumps(server.url)}\n' if server is not None else "")
            )
            env = {**os.environ, "CODETEAM_MANIFEST": str(manifest)}
            output, errors = StringIO(), StringIO()
            team = compose_team(
                session, session.Team(str(manifest)), files=files, clock=clock, proc=proc,
                env=env, home=home, log=partial(print, file=errors),
                seats_factory=LegacySeats, probe_factory=NativeCliProbe,
            )
            open_memory = partial(
                team_memory, team.data.manifest, team.manifest, team.home, home,
                net=BoundNet(server) if server is not None else None,
            )
            team.memory = LazyTeamMemory(open_memory)
            ports = CommandPorts(
                files=files, clock=clock, proc=proc, git=GitAdapter(proc, files, env=env),
                env=env, inbox=home / "creator-inbox.log", out=partial(print, file=output),
                err=partial(print, file=errors), open_team=_unexpected,
                channels=attrgetter("ports.seats.session"), record_wait=_unexpected, post=_unexpected,
                zone_folders=_unexpected, someone_inside=_unexpected, route_away=_unexpected,
                memory_check=partial(
                    verb_access, tomllib.loads(manifest.read_text()), env,
                    machine_toml=machine, manifest_path=manifest, files=files,
                ),
            )
            cases.append(SimpleNamespace(team=team, ports=ports, output=output, open_memory=open_memory))
        yield SimpleNamespace(first=cases[0], second=cases[1], backend=backend)
