# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.runtime.init.branch_step import _fill_answers


@pytest.mark.parametrize('record,expected', [
    ({}, {}),
    ({'mirror_remote': 'origin'}, {}),
    ({'mirror_remote': 'backup'}, {'mirror_remote': 'backup'}),
    ({'mirror_remote': ''}, {'mirror_remote': ''}),
], ids=['absent', 'origin', 'private', 'off'])
def test_fill_answers(runtime_session, record, expected):
    team = SimpleNamespace(manifest=Path('/team/manifest.toml'), m={})
    files = runtime_session.ports.files
    files.ensure_folder(team.manifest.parent)
    files.write_text(team.manifest, '')
    branches = {'candidate': 'candidate', 'main': 'main'}
    _fill_answers(runtime_session, team, {'branches': branches, **record})
    assert team.m == {'branches': branches, **expected}
