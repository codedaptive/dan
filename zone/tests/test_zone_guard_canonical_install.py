# codechi:test zut
from pathlib import Path

import pytest

from dan.hooks.canonical_install import canonical_install


@pytest.mark.parametrize("home, expected", [
    (Path("/home/test"), Path("/home/test/devlop/team-dan/design/dan")),
    (Path("/Users/someone"), Path("/Users/someone/devlop/team-dan/design/dan")),
])
def test_canonical_install(home, expected):
    assert canonical_install(home) == expected
