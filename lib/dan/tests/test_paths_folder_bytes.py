# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.paths.folder_bytes import folder_bytes


@pytest.mark.parametrize("entries,folders,expected", [
    pytest.param({"/t/a/one": "abc", "/t/a/b/two": "12345"}, ["/t/a"], {"/t/a": 8}, id="nested"),
    pytest.param({}, ["/t/missing"], {"/t/missing": 0}, id="missing"),
    pytest.param({"/t/a/one": "abc", "/t/b/two": "12345"}, [Path("/t/a"), "/t/b"], {"/t/a": 3, "/t/b": 5}, id="two-folders"),
])
def test_folder_bytes(entries, folders, expected):
    files = FakeFiles(clock=FakeClock())
    for path, contents in entries.items():
        files.ensure_folder(Path(path).parent)
        files.write_text(path, contents)
    assert folder_bytes(files, folders) == expected
