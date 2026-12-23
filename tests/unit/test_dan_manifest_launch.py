# codechi:test zut
from pathlib import Path

from dan.manifest.launch import launch_settings


def test_launch_settings():
    settings = launch_settings(Path('/ledger'), Path('/h/team'), Path('/t'), None, '1h', [], False)
    assert settings['statusLine'] == {
        'type': 'command',
        'command': "'/t/bin/codeteam-statusline' '/h/team'",
    }
