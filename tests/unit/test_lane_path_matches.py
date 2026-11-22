import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'share'))


@pytest.mark.parametrize('rel, pat, expected', [
    ('share/lane_walls.py', 'share/lane_walls.py', True),
    ('v2/tests/x.py', 'v2', True),
    ('v2x/a.py', 'v2', False),
    ('tests/unit/deep/x.py', 'tests/*.py', True),
    ('share/lane_walls.py', 'share/lane_*', True),
    ('docs/a.md', 'share/*', False),
    ('V2/x', 'v2', False),
    ('Share/Lane.py', 'share/*', False),
], ids=['exact', 'folder-prefix', 'not-folder-prefix', 'glob-crosses-slash',
        'glob-name', 'glob-non-match', 'folder-case', 'glob-case'])
def test_path_matches(rel, pat, expected):
    from lane_path_matches import path_matches
    assert path_matches(rel, pat) == expected
