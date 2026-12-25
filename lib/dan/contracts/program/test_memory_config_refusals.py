import json
from functools import partial
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet
from dan.program.team_memory import team_memory


@pytest.fixture(params=["repo-files"])
def refusal_leg(request: pytest.FixtureRequest, tmp_path: Path) -> tuple:
    team_home = tmp_path / "team"
    user_home = tmp_path / "user"
    plugin = user_home / ".claude" / "plugins" / "installed_plugins.json"
    plugin.parent.mkdir(parents=True)
    plugin.write_text(json.dumps({"plugins": {"mootx01@marketplace": []}}))
    net = FakeNet(FakeClock())
    manifest = str(tmp_path / "team.toml")
    store = team_memory({"product": "a", "memory": {"backend": "files"}},
                        manifest, team_home, user_home, net=net)
    refusals = [
        ("explicit moot without repo_url", "[memory] repo_url", partial(team_memory,
         {"product": "a", "memory": {"backend": "moot"}}, manifest, team_home, user_home, net=net)),
        ("plugin pick without repo_url", "[memory] repo_url", partial(team_memory,
         {"product": "a"}, manifest, team_home, user_home, net=net)),
    ]

    def snapshot() -> tuple:
        return ({p.relative_to(tmp_path): p.read_bytes() for root in (team_home, user_home)
                 for p in root.rglob("*") if p.is_file()}, list(net.requests))

    return store, refusals, snapshot
