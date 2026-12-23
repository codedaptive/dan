# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.errors import FileError
from dan.team.team_hook import team_hook


@pytest.mark.parametrize(("name", "key", "kind", "cwd"), [
    ("alpha", "alpha", "lane", "/home/user/base"),
    ("Coordinator-alpha", "alpha", "lane", "/home/user/base"),
    ("cOoRdInAtOr-AlPhA", "alpha", "lane", "/home/user/base"),
    ("fixture-alpha", "alpha", "lane", "/home/user/base"),
    ("orc", "orc", "staff", "/home/user/repo"),
    ("unknown", None, None, None),
    ("Orchestrator", "orc", "staff", "/home/user/repo"),
    ("Designer", "Designer", "staff", "/home/user/base"),
    ("Backporter", None, None, None),
])
def test_team_hook_session(name, key, kind, cwd):
    files = FakeFiles("/home/user/base/team", clock=FakeClock())
    files.write_text("/home/user/team.toml", '''\
product = "fixture"
repo = "~/repo"
worktree_root = "~/base"
[[assistants]]
name = "Designer"
[[assistants]]
name = "Backporter"
external = true
home = "~/backporter"
''')
    files.write_text("/home/user/base/team/team.json", '{"lanes": {"alpha": {"path": "pkg/alpha"}}}')

    session = team_hook(files, "~/team.toml").session(name)

    if key is None:
        assert session is None
    else:
        assert session is not None
        assert (session.key, session.kind, session.cwd) == (key, kind, Path(cwd))


@pytest.mark.parametrize(("team_json", "error", "match"), [
    (None, FileError, None),
    ("{}", ValueError, "lanes"),
    ('{"other": 1}', ValueError, "lanes"),
], ids=["missing", "empty", "no-lanes"])
def test_team_hook_refuses_team_json_without_lanes(team_json, error, match):
    files = FakeFiles("/home/user/base/team", clock=FakeClock())
    files.write_text("/home/user/team.toml", 'product = "fixture"\nworktree_root = "~/base"\n')
    if team_json is not None:
        files.write_text("/home/user/base/team/team.json", team_json)

    with pytest.raises(error, match=match):
        team_hook(files, "~/team.toml")
