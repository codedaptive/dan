# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.mirror_ran import mirror_ran


@pytest.mark.parametrize("text,expected", [
    pytest.param('{"started": 1.0, "succeeded": 2.0}', True, id="record-present"),
    pytest.param(None, False, id="no-file"),
    pytest.param("not json", False, id="invalid-json"),
])
def test_mirror_ran(text, expected):
    files = FakeFiles(Path("/"), clock=FakeClock())
    home = Path("/team")
    if text is not None:
        path = home / "v2" / "mirror-success.json"
        files.ensure_folder(path.parent)
        files.write_text(path, text)
    assert mirror_ran(files, home) is expected
