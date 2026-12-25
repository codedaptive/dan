# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.errors import FileError
from dan.team.team_hook import team_hook


@pytest.mark.parametrize(("name", "key", "kind", "cwd", "home"), [
    ("alpha", "alpha", "lane", "/home/user/base", "/home/user/base/workcrews/alpha"),
    ("Coordinator-alpha", "alpha", "lane", "/home/user/base", "/home/user/base/workcrews/alpha"),
    ("cOoRdInAtOr-AlPhA", "alpha", "lane", "/home/user/base", "/home/user/base/workcrews/alpha"),
    ("fixture-alpha", "alpha", "lane", "/home/user/base", "/home/user/base/workcrews/alpha"),
    ("orc", "orc", "staff", "/home/user/repo", "/home/user/base/design/Orchestrator"),
    ("unknown", None, None, None, None),
    ("Orchestrator", "orc", "staff", "/home/user/repo", "/home/user/base/design/Orchestrator"),
    ("Designer", "Designer", "staff", "/home/user/base", "/home/user/base/design/Designer"),
    ("Backporter", "Backporter", "staff", "/home/user/base", "/home/user/backporter"),
    ("Drifter", "Drifter", "staff", "/home/user/base", None),
])
def test_team_hook_session(name, key, kind, cwd, home):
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
[[assistants]]
name = "Drifter"
external = true
''')
    files.write_text("/home/user/base/team/team.json", '{"lanes": {"alpha": {"path": "pkg/alpha"}}}')

    session = team_hook(files, "~/team.toml").session(name)

    if key is None:
        assert session is None
    else:
        assert session is not None
        assert (session.key, session.kind, session.cwd) == (key, kind, Path(cwd))
        assert session.home == (None if home is None else Path(home))


@pytest.mark.parametrize("product_line", [
    pytest.param("", id="missing"),
    pytest.param('product = ""\n', id="blank"),
])
def test_team_hook_falls_back_to_manifest_stem(product_line):
    files = FakeFiles("/home/user/base/team", clock=FakeClock())
    files.write_text("/home/user/acme.toml", product_line + '''\
worktree_root = "~/base"
repo = "~/repo"
[[assistants]]
name = "Backporter"
external = true
home = "~/backporter"
''')
    files.write_text("/home/user/base/team/team.json", '{"lanes": {"alpha": {"path": "pkg/alpha"}}}')

    team = team_hook(files, "~/acme.toml")

    assert team.session("orc").agent == "acme-orc"
    assert team.session("Backporter").agent == "acme-backporter"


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
