import json
from collections.abc import Callable
from functools import partial
from pathlib import Path
from uuid import uuid4

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.contracts.validation.bound_net import BoundNet
from dan.contracts.validation.moot_server import moot_server  # noqa: F401
from dan.contracts.validation.other_moot_server import other_moot_server  # noqa: F401
from dan.contracts.validation.scratch_moot_record import ScratchMoot
from dan.model.handoff import Handoff
from dan.ports.team_memory import TeamMemory
from dan.program.team_memory import central_memory as build_central
from dan.program.team_memory import memory_policy
from dan.program.team_memory import team_memory as build_repo


def _moot(tmp_path: Path, server: ScratchMoot) -> TeamMemory:
    questions = TeamMemoryFiles(LocalFiles(), tmp_path)
    return MootTeamMemory(BoundNet(server), f"dan-contract-{uuid4().hex}", f"p{uuid4().hex}",
                          questions, url=server.url)


@pytest.fixture
def team_memory(tmp_path: Path, moot_server: ScratchMoot) -> TeamMemory:
    return _moot(tmp_path, moot_server)


@pytest.fixture
def store_state(team_memory: TeamMemory) -> Callable[[], object]:
    def snapshot() -> object:
        return team_memory.decisions(), team_memory.decisions(replaced=True)

    return snapshot


@pytest.fixture
def blank_who() -> bool:
    return True


@pytest.fixture
def other_memory(tmp_path_factory: pytest.TempPathFactory, other_moot_server: ScratchMoot) -> TeamMemory:
    return _moot(tmp_path_factory.mktemp("other"), other_moot_server)


@pytest.fixture
def stray_memory(tmp_path: Path, moot_server: ScratchMoot) -> TeamMemory:
    LocalFiles().write_atomic(tmp_path / "questions.md", "# Open questions for the user\n\n- not a question\n")
    return _moot(tmp_path, moot_server)


@pytest.fixture
def scope_stores(tmp_path: Path, moot_server: ScratchMoot,
                 other_moot_server: ScratchMoot) -> tuple[TeamMemory, TeamMemory, TeamMemory, TeamMemory]:
    team = f"dan-contract-{uuid4().hex}"
    other_team = f"dan-contract-{uuid4().hex}"
    user_home = tmp_path / "home"
    user_home.mkdir()
    machine = tmp_path / "machine.toml"
    machine.write_text(f'[memory.central]\nbackend = "moot"\nurl = "{other_moot_server.url}"\n')
    repo = build_repo({"product": team, "memory": {"backend": "moot", "repo_url": moot_server.url}},
                      str(tmp_path / "a.toml"), tmp_path / "team-a", user_home, net=BoundNet(moot_server))
    central = build_central(team, tmp_path / "team-a", machine,
                            repo_url=moot_server.url, net=BoundNet(other_moot_server))
    other = build_central(other_team, tmp_path / "team-b", machine,
                          repo_url=moot_server.url, net=BoundNet(other_moot_server))
    other_repo = build_repo({"product": other_team, "memory": {"backend": "moot", "repo_url": moot_server.url}},
                            str(tmp_path / "b.toml"), tmp_path / "team-b", user_home, net=BoundNet(moot_server))
    return repo, central, other, other_repo


@pytest.fixture(params=["repo-moot", "central-moot"])
def refusal_leg(request: pytest.FixtureRequest, tmp_path: Path, moot_server: ScratchMoot,
                other_moot_server: ScratchMoot) -> tuple:
    team = f"dan-contract-{uuid4().hex}"
    team_home = tmp_path / "team"
    user_home = tmp_path / "user"
    plugin = user_home / ".claude" / "plugins" / "installed_plugins.json"
    plugin.parent.mkdir(parents=True)
    plugin.write_text(json.dumps({"plugins": {"mootx01@marketplace": []}}))
    manifest = str(tmp_path / "team.toml")
    if request.param == "repo-moot":
        net = BoundNet(moot_server)
        store = build_repo({"product": team, "memory": {"backend": "moot", "repo_url": moot_server.url}},
                           manifest, team_home, user_home, net=net)
        store.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "Initial"))
        refusals = [
            ("explicit moot without repo_url", "[memory] repo_url", partial(build_repo,
             {"product": team, "memory": {"backend": "moot"}}, manifest, team_home, user_home, net=net)),
            ("plugin pick without repo_url", "[memory] repo_url", partial(build_repo,
             {"product": team}, manifest, team_home, user_home, net=net)),
        ]
    else:
        net = BoundNet(other_moot_server)
        good = tmp_path / "good.toml"
        good.write_text(f'[memory.central]\nbackend = "moot"\nurl = "{other_moot_server.url}"\n')
        store = build_central(team, team_home, good, repo_url=moot_server.url, net=net)
        bad_configs = [
            ("missing machine", "[memory.central]", None),
            ("broken machine", "[memory.central]", "[broken"),
            ("missing central", "[memory.central]", '[memory.policy]\ncatalog = "/scratch"\n'),
            ("files backend", "[memory.central] backend", '[memory.central]\nbackend = "files"\n'),
            ("central folder", "[memory.central] folder",
             f'[memory.central]\nbackend = "moot"\nurl = "{other_moot_server.url}"\nfolder = "x"\n'),
            ("missing central url", "[memory.central] url", '[memory.central]\nbackend = "moot"\n'),
        ]
        refusals = []
        for index, (name, token, text) in enumerate(bad_configs):
            machine = tmp_path / f"bad-{index}.toml"
            if text is not None:
                machine.write_text(text)
            refusals.append((name, token, partial(build_central, team, team_home, machine,
                                                  repo_url=moot_server.url, net=net)))
        refusals.append(("missing policy", "[memory.policy]", partial(memory_policy, team, good)))

    def snapshot() -> tuple:
        files = {p.relative_to(tmp_path): p.read_bytes() for root in (team_home, user_home)
                 for p in root.rglob("*") if p.is_file()}
        handoff = (store.handoff("A"),) if request.param == "repo-moot" else ()
        return store.decisions(replaced=True), store.milestone_status(), store.open_questions(), files, handoff

    return store, refusals, snapshot
