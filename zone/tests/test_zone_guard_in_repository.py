# codechi:test zut
import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.hooks.session import Session
from dan.hooks.zone_guard.in_repository import in_repository
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("path, expected", [
    pytest.param("/home/test/devlop/team-dan/design/dan/bin/x", True, id="production-child"),
    pytest.param("/home/test/devlop/team-dan/design/dan", True, id="production-root"),
    pytest.param("/home/test/devlop/TEAM-DAN/design/dan/x", True, id="production-casefold"),
    pytest.param("/home/test/devlop/codeteam/bin/x", False, id="old-production"),
    pytest.param("/home/test/devlop/team-dan/design/danx/y", False, id="production-prefix"),
])
def test_in_repository(path, expected):
    files = FakeFiles(clock=FakeClock())
    files.ensure_folder("/home/test/devlop/team-dan/design/dan")
    ctx = Session(**hook_inputs({"HOME": "/home/test"}, files=files))
    assert in_repository(ctx, path) is expected
