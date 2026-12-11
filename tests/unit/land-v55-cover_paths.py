import importlib
import json
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_cover_paths_unit")


@pytest.mark.parametrize("answer,tool,paths,expected", [
    pytest.param({'checks': [{'covers': ['bin', 'scripts/interface', 'tests/unit']},
                             {'covers': ['tests/unit', 'bin']}]}, '/ccjin', ['tests/unit/x.py'],
                 ['bin', 'scripts/interface', 'tests/unit'], id='matching-checks-deduplicate'),
    pytest.param({'checks': [{'covers': ['bin']}]}, '/ccjin', ['tests/unit/x.py'], [], id='no-match'),
    pytest.param({'checks': [{'covers': []}]}, '/ccjin', ['tests/unit/x.py'], [], id='empty-covers'),
    pytest.param('not json', '/ccjin', ['tests/unit/x.py'], [], id='unreadable'),
    pytest.param({'checks': []}, None, ['tests/unit/x.py'], [], id='no-ccjin'),
])
def test_cover_paths(tmp_path, monkeypatch, answer, tool, paths, expected):
    monkeypatch.setattr(cl, 'find_tool', lambda name: (tool, ('PATH', 'local')))
    monkeypatch.setattr(cl.subprocess, 'run', lambda *args, **kwargs: SimpleNamespace(
        stdout=answer if isinstance(answer, str) else json.dumps(answer), returncode=0))
    assert cl.cover_paths(tmp_path, paths) == expected
