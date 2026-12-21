# codechi:test zut
import os
from pathlib import Path

import pytest

from dan.buildq.slot.real_tool_on_path import real_tool_on_path


@pytest.mark.parametrize(
    "entries,records,links,skip,unreadable,expected",
    [
        pytest.param(
            ("/a", "/b"),
            (("/wrappers/codeteam-slot", "tool", 0o755), ("/b/cargo", "real", 0o755)),
            (("/a/cargo", "/wrappers/codeteam-slot"),), (), False, "/b/cargo",
            id="wrapper-by-resolved-name",
        ),
        pytest.param(
            ("/a", "/b"),
            (("/a/cargo", "exec codeteam-slot", 0o755), ("/b/cargo", "real", 0o755)),
            (), (), False, "/b/cargo", id="wrapper-by-text",
        ),
        pytest.param(
            ("/a", "/b"), (("/a/cargo", "real", 0o755), ("/b/cargo", "real", 0o755)),
            (), (), True, "/a/cargo", id="unreadable-is-real",
        ),
        pytest.param(
            ("/alias", "/b"),
            (("/actual/cargo", "real", 0o755), ("/b/cargo", "real", 0o755)),
            (("/alias", "/actual"),), (Path("/actual"),), False, "/b/cargo",
            id="skip-resolved-directory",
        ),
        pytest.param(
            ("/a", "/b"), (("/a/cargo", "real", 0o644), ("/b/cargo", "real", 0o755)),
            (), (), False, "/b/cargo", id="non-executable",
        ),
        pytest.param(
            ("", "/a"), (("cargo", "real", 0o755), ("/a/cargo", "real", 0o755)),
            (), (), False, "/a/cargo", id="empty-entry",
        ),
        pytest.param(("/a", "/b"), (), (), (), False, None, id="no-match"),
    ],
)
def test_real_tool_on_path(unreadable_files, entries, records, links, skip, unreadable, expected):
    files = unreadable_files("/a", "/b", "/actual", "/wrappers", unreadable=("/a/cargo",) if unreadable else ())
    for path, content, mode in records:
        files.write_text(path, content, mode=mode)
    for path, target in links:
        files.symlink(path, target)
    assert real_tool_on_path(files, "cargo", os.pathsep.join(entries), skip) == expected
