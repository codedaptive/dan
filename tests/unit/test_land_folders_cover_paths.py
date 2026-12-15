from unittest.mock import Mock

import pytest
from dan.landing.folders import roots
from dan.testing.landing_folders import folder_case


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
    ports = folder_case(find_tool=lambda name: (tool, ("PATH", "local")),
                        ccjin_answer=Mock(return_value=answer.get("checks") if isinstance(answer, dict) else None),
                        in_cover=lambda covers, paths: any(path.startswith(c + "/") for c in covers for path in paths))
    assert roots.cover_paths(ports, tmp_path, paths) == expected
    if tool:
        ports.ccjin_answer.assert_called_once_with(tool, ["checks", "--json"], tmp_path, {})
    else:
        ports.ccjin_answer.assert_not_called()
