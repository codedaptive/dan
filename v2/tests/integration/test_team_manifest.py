from types import SimpleNamespace

import pytest

from test_say import no_live_teams  # noqa: F401 (autouse fixture: no test reads the live teams/)
from codeteam2.cli.team_manifest import team_manifest
from conftest import integration_module

pytestmark = integration_module


@pytest.mark.parametrize("product,files,expected", [
    pytest.param("jin", {"jin.toml": b'product = "jin"\n'}, "jin.toml", id="filename-match"),
    pytest.param("jin", {"jin-team.toml": b'product = "jin"\n'}, "jin-team.toml", id="product-key"),
    pytest.param("Jin", {"jin-team.toml": b'product = "JIN"\n'}, "jin-team.toml", id="case-insensitive"),
    pytest.param("jin", {"other.toml": b'product = "other"\n'}, None, id="no-match"),
    pytest.param("jin", {"a-bad.toml": b'product = [\n', "z-good.toml": b'product = "jin"\n'},
                 "z-good.toml", id="malformed-skipped"),
    pytest.param("jin", {"a-bad.toml": b'\xff\xfe', "z-good.toml": b'product = "jin"\n'},
                 "z-good.toml", id="undecodable-skipped"),
    pytest.param("jin", {"teams/jin-team.toml": b'product = "JIN"\n'},
                 "teams/jin-team.toml", id="manifest-checkout-only"),
    pytest.param("jin", {"z-local.toml": b'product = "jin"\n', "teams/jin.toml": b'product = "jin"\n'},
                 "z-local.toml", id="manifest-local-first"),
    pytest.param("jin", {"teams/other.toml": b'product = "other"\n'}, None, id="manifest-neither"),
    pytest.param("codeteam-jj", {"teams/codeteam-jj.toml": None}, None, id="manifest-skip-self"),
])
def test_team_manifest(tmp_path, no_live_teams, product, files, expected):
    no_live_teams.mkdir()
    (tmp_path / "codeteam.toml").write_text('product = "dan"\n')
    for name, contents in files.items():
        if contents is None:
            (tmp_path / name).symlink_to(tmp_path / "codeteam.toml")
        else:
            (tmp_path / name).write_bytes(contents)
    team = SimpleNamespace(manifest=str(tmp_path / "codeteam.toml"))
    assert team_manifest(team, product) == (tmp_path / expected if expected else None)
