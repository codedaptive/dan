# codechi:test zit
import shlex
import tomllib

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from test_scheduler_codex_refused import codex_start


@pytest.mark.parametrize("codex_start,reason", [
    (("policy-present", b"codex-cli 0.179.0\n"), None),
    (("policy-present", b"codex-cli 0.180.0\n"), "codex-version-mismatch: binary 0.180.0, record 0.179.0"),
    (("policy-present", b"unknown\n"), "codex-version-unreadable"),
], indirect=["codex_start"])
def test_start_codex_version(codex_start, reason):
    team, session, rt, panes, _, home, codex_home = codex_start
    files = team.ports.files
    assert rt.start(session, {}) is True
    team.read_codex_policy.assert_called_once_with()
    fault_path = fault_log_path(str(home))
    if reason is None:
        assert not files.exists(fault_path) or not files.read_text(fault_path).splitlines()
    else:
        assert files.exists(fault_path)
        faults = files.read_text(fault_path).splitlines()
        assert len(faults) == 1
        fault = parse_fault_line(faults[0])
        assert fault is not None
        assert fault.reason == reason
    profiles = files.glob(codex_home, "dan-team-a-*.config.toml")
    assert len(profiles) == 1
    profile = tomllib.loads(files.read_text(profiles[0]))
    assert profile["plugins"] == {"ccdan@dan-team": {"enabled": True}}
    instructions = profile["developer_instructions"]
    assert instructions.startswith("synthetic role")
    target = team.ports.seats.launch_target(team.team_json(), session.key)
    canonical = target.session_dir / "ledger/reports/handoff.md"
    assert instructions.count(str(canonical)) == 1
    assert str(target.session_dir / "ledger/handoff.md") not in instructions
    script = team.dir / "launch" / "a.sh"
    assert len(panes.runs) == 1
    assert panes.runs[0][1] == f"bash {script}"
    argv = shlex.split(next(line for line in files.read_text(script).splitlines() if line.startswith("exec ")))
    assert argv[0:2] == ["exec", "/synthetic/codex"]
    assert argv[argv.index("-p") + 1] == profiles[0].name.removesuffix(".config.toml")
