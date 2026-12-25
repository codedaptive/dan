# codechi:test zut
from pathlib import Path

import pytest

from dan.manifest.launch import export_rows, launch_settings


def test_launch_settings():
    settings = launch_settings(Path('/ledger'), Path('/h/team'), Path('/t'), None, '1h', [], False)
    assert settings['statusLine'] == {
        'type': 'command',
        'command': "'/t/bin/codeteam-statusline' '/h/team'",
    }


@pytest.mark.parametrize('product,team', [('alpha', 'alpha'), (None, 'w0'), ('', 'w0')], ids=['product', 'none', 'empty'])
def test_export_rows(product, team):
    rows = export_rows({}, Path('/s'), 'orc', 'Orc', Path('/t'), Path('/teams/w0.toml'), 'claude-x', 'high',
                       None, None, ['/t/bin'], False, raw_env={}, product=product)
    assert rows.index(('CODETEAM_TEAM', team)) == rows.index(('CODETEAM_MANIFEST', '/teams/w0.toml')) + 1
    assert rows[-1][0] == 'PATH'
