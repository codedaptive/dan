# codechi:test zut
from io import StringIO

import pytest

from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.session import CheckPorts
from dan.runtime.check_team.setup import check


@pytest.mark.parametrize(
    ("unreadable", "expected", "added_failures"),
    [
        pytest.param(None, [
            "  PASS handoff readable: orc",
            "  PASS handoff readable: designer",
            "  PASS handoff readable: runtime",
        ], 0, id="all-readable"),
        pytest.param("designer", [
            "  PASS handoff readable: orc",
            "  FIX  handoff readable: designer  -> permission denied",
            "  PASS handoff readable: runtime",
        ], 1, id="one-unreadable"),
    ],
)
def test_check_team_handoff_readability(unreadable, expected, added_failures, shared_files, tmp_path):
    files = shared_files
    files.ensure_folder(tmp_path / "teams")
    manifest = tmp_path / "teams" / "example.toml"
    files.write_text(manifest, 'repo = "/repo"\n[[assistants]]\nname = "designer"\n'
                               '[[lanes]]\nname = "runtime"\n')
    files.symlink(tmp_path / "teams" / "link.toml", manifest)
    proc = FakeProc(files.clock)
    for program in ("git", "make", "launchctl"):
        proc.programs[program] = lambda _: (0, Result(0))
    out = StringIO()
    failures = []
    ports = CheckPorts(
        files=files, proc=proc, stdout=lambda: out, home=tmp_path, root=tmp_path,
        catalog=tmp_path / "catalog", uid=None, env={}, find_tool=lambda *_: None,
        package_checks=lambda *_: [], record_ignore_checks=lambda *_: [], failure=lambda: failures.append(None),
    )

    check(ports, "link", lambda manifest, seat: None)
    baseline = len(failures)
    assert baseline == sum(line.startswith("  FIX  ") for line in out.getvalue().splitlines())
    out.seek(0)
    out.truncate()
    asked = []

    def handoff_readable(path, seat):
        asked.append((path, seat))
        return "permission denied" if seat == unreadable else None

    check(ports, "link", handoff_readable)

    assert [line for line in out.getvalue().splitlines() if "handoff readable" in line] == expected
    assert len(failures) - 2 * baseline == added_failures
    assert asked == [(manifest, "orc"), (manifest, "designer"), (manifest, "runtime")]
