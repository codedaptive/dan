"""preflight_lookup_cli's index check; a ZIT because it makes real .codegraph folders."""
from unittest.mock import sentinel

import pytest


@pytest.mark.parametrize("database", [True, False], ids=["db-present", "db-absent"])
def test_preflight_lookup_cli_indexed(preflight_lookup_cli_module, tmp_path, database, monkeypatch):
    module = preflight_lookup_cli_module
    (tmp_path / ".codegraph").mkdir()
    if database:
        (tmp_path / ".codegraph" / "codegraph.db").touch()
    monkeypatch.setenv("CODETEAM_MANIFEST", "team.toml")
    files = ["one.py"]

    module.preflight_lookup_cli(".", files)

    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), files, sentinel.codegraph_run, database,
    )
