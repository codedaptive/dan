# codechi:test zit
import pytest


def test_team_seats(runtime_session, shared_files, tmp_path):
    manifest = tmp_path / "demo.toml"
    shared_files.write_text(manifest, '''\
product = "demo"
repo = "~/repo"
base = "main"
[[assistants]]
name = "Ext"
external = true
home = "~/ext-home"
[[assistants]]
name = "Kong"
tier = "design"
''')
    team = runtime_session.Team(manifest)
    assert team.seats() == ["orc", "Ext", "Kong"]
    assert team.staff() == ["orc", "Kong"]
    assert team.session_dir("Ext") == tmp_path / "ext-home"


@pytest.mark.parametrize(
    "fields, expected_home",
    [
        pytest.param('home = ""\nworktree = "~/ext-wt"\n', "ext-wt", id="empty-home"),
        pytest.param("", None, id="no-home-or-worktree"),
    ],
)
def test_external_assistant_home(runtime_session, shared_files, tmp_path, fields, expected_home):
    manifest = tmp_path / "demo.toml"
    shared_files.write_text(manifest, '''\
product = "demo"
repo = "~/repo"
base = "main"
[[assistants]]
name = "Ext"
external = true
''' + fields)
    if expected_home is None:
        with pytest.raises(SystemExit, match="external assistant Ext needs `home`"):
            runtime_session.Team(manifest)
        return
    team = runtime_session.Team(manifest)
    assert team.session_dir("Ext") == tmp_path / expected_home
    assert team.assistant_cwd("Ext") == tmp_path / expected_home
