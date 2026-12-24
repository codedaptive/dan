# codechi:test zut
from pathlib import Path

import pytest

from dan.manifest.launch import export_rows, launch_settings, session_variables


def test_launch_settings():
    settings = launch_settings(Path('/ledger'), Path('/h/team'), Path('/t'), None, '1h', [], False)
    assert settings['statusLine'] == {
        'type': 'command',
        'command': "'/t/bin/codeteam-statusline' '/h/team'",
    }


@pytest.mark.parametrize("defaults,env,expected", [
    pytest.param({"JJ_CONFIG": "default", "KEEP": "yes"}, {"JJ_CONFIG": "/ignored"},
                 {"KEEP": "yes"}, id="remove-jj-config"),
    pytest.param({"KEY": "default"}, {"KEY": "override"}, {"KEY": "override"}, id="env-overrides"),
    pytest.param({"KEEP": "yes"}, {}, {"KEEP": "yes"}, id="defaults-kept"),
])
def test_session_variables(defaults, env, expected):
    assert session_variables(defaults, env) == expected


@pytest.mark.parametrize('product,team', [('alpha', 'alpha'), (None, 'team'), ('', 'team')], ids=['product', 'none', 'empty'])
def test_export_rows(product, team):
    rows = export_rows(
        {"JJ_CONFIG": "/ignored", "EXAMPLE": "value"}, "/scratch", "seat", "Display", "/tool",
        "/team.toml", "model", "high", None, 100000, ["/tool/bin", "/other/bin"], raw_env={},
        product=product,
    )
    assert rows.index(("CODETEAM_TEAM", team)) == rows.index(("CODETEAM_MANIFEST", "/team.toml")) + 1
    assert rows[-2:] == [("PATH", "/tool/bin:/other/bin:$PATH"), ("JJ_CONFIG", None)]
    assert [value for key, value in rows if key == "JJ_CONFIG"] == [None]
