# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.assistant_stem import assistant_stem


@pytest.mark.parametrize("name, row, file_present, expected", [
    ("Designer-Q", {"role": "Designer", "agent": "helper"}, True, "designer"),
    ("Director-Q", {"role": "Designer", "agent": "director"}, True, "director"),
    ("Director-X", {"agent": "director"}, True, "director"),
    ("Reviewer-Q", {"agent": "kong"}, True, "kong"),
    ("Director-X", {"agent": "director"}, False, "director-x"),
    ("Helper", {}, False, "helper"),
], ids=["role-wins", "director-with-role", "director-file", "agent-file", "agent-no-file", "no-agent"])
def test_assistant_stem(name, row, file_present, expected):
    files = FakeFiles(Path("/roles-root"), clock=FakeClock())
    roles_dir = Path("/roles-root/roles")
    if file_present:
        files.ensure_folder(roles_dir / "assistants")
        files.write_text(roles_dir / "assistants" / f"{row['agent']}.md", "template")
    assert assistant_stem(files, roles_dir, name, row) == expected
