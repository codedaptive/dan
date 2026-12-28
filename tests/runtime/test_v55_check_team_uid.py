# codechi:test zut
from io import StringIO

import pytest

from dan.fakes.proc import FakeProc
from dan.model.jobs import PREFIX
from dan.model.process import Result
from dan.ports.session import CheckPorts
from dan.runtime.check_team.setup import check


@pytest.mark.parametrize(
    ("uid", "expected"),
    [
        pytest.param(None, [], id="no-uid"),
        pytest.param(501, [
            ("launchctl", "print", f"gui/501/{PREFIX}.codeteam-land.example"),
            ("launchctl", "print", f"gui/501/{PREFIX}.codeteam-validate.example"),
        ], id="uid-501"),
    ],
)
def test_check_team_runner_uid(uid, expected, shared_files, tmp_path):
    files = shared_files
    files.ensure_folder(tmp_path / "teams")
    files.write_text(tmp_path / "teams" / "example.toml", 'repo = "/repo"\n[land]\nenabled = true\n')
    proc = FakeProc(files.clock)
    for program in ("git", "make", "launchctl"):
        proc.programs[program] = lambda _: (0, Result(0))
    out = StringIO()
    ports = CheckPorts(
        files=files, proc=proc, stdout=lambda: out, home=tmp_path, root=tmp_path,
        catalog=tmp_path / "catalog", uid=uid, env={}, find_tool=lambda *_: None,
        package_checks=lambda *_: [], record_ignore_checks=lambda *_: [], failure=lambda: None,
    )

    check(ports, "example", lambda manifest, seat: None)

    assert [p.invocation.argv for p in proc.processes.values() if p.invocation.argv[0] == "launchctl"] == expected
    lines = out.getvalue().splitlines()
    for name in ("v5: queue-run runs", "v5: validate-run runs"):
        assert not any("FIX" in line and name in line for line in lines)
        assert any("PASS" in line and name in line for line in lines) == (uid is not None)
