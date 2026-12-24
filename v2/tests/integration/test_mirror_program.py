# codechi:test rit
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


pytestmark = pytest.mark.program


@pytest.mark.parametrize("mode,refs,budget,expected_pushes,success", [
    pytest.param("hang", ("a:a",), "3", ["a:a"], False, id="a-hanging-push-killed"),
    pytest.param("hook", ("a:a",), "3", ["a:a"], False, id="hook-child-blocked-on-write"),
    pytest.param("budget", ("a:a", "b:b", "c:c", "d:d"), "2.5", ["a:a b:b c:c d:d", "a:a"], False, id="budget-stops-fallback"),
    pytest.param("success", ("a:a", "b:b"), "3", ["a:a b:b"], True, id="full-success-writes-record"),
])
def test_mirror_program(tmp_path, mode, refs, budget, expected_pushes, success):
    tools = tmp_path / "tools"
    tools.mkdir()
    fifo = tmp_path / "fifo"
    os.mkfifo(fifo)
    git = tools / "git"
    git.write_text('''#!/bin/sh
printf '%s' "$PYTHONPATH" > "$SEEN"
if [ "$3" = rev-parse ]; then exit 0; fi
shift 5
printf '%s\\n' "$*" >> "$CALLS"
case "$MODE" in
  success) exit 0;;
  budget) if [ "$#" -gt 1 ]; then exit 1; fi;;
  hook) sh -c 'echo x > "$FIFO"' & echo $! > "$PIDFILE"; wait; exit 1;;
esac
sleep 30
''')
    git.chmod(0o755)
    v1 = tools / "v1"
    v1.write_text('#!/bin/sh\necho sweep >> "$SWEEPS"\n')
    v1.chmod(0o755)
    calls, sweeps, pidfile = (tmp_path / name for name in ("calls", "sweeps", "pid"))
    calls.write_text("")
    record = tmp_path / "record"
    record.write_text('{"old": true}')
    env = dict(os.environ, PATH=f"{tools}:/usr/bin:/bin", PYTHONPATH=str(Path(__file__).resolve().parents[3] / "lib"),
               HOME=str(tmp_path), CT_REPO="/repo", CT_REMOTE="origin", CT_V1=str(v1), CT_MANIFEST="/m",
               CT_CHILD_S="1", CT_BUDGET_S=budget, CT_RECORD=str(record), CT_FOLDER=str(tmp_path), CT_PYTHONPATH="/hooks/lib", SEEN=str(tmp_path / "seen"),
               CALLS=str(calls), SWEEPS=str(sweeps), PIDFILE=str(pidfile), FIFO=str(fifo), MODE=mode)
    result = subprocess.run([sys.executable, "-m", "dan.program.mirror", *refs], env=env,
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "seen").read_text() == "/hooks/lib"
    pushes = calls.read_text().splitlines()
    if mode == "budget":
        assert pushes in (expected_pushes, expected_pushes + ["b:b"], expected_pushes + ["b:b", "c:c"])
    else:
        assert pushes == expected_pushes
    assert sweeps.exists() is (mode != "budget")
    data = json.loads(record.read_text())
    if success:
        assert set(data) == {"started", "succeeded"}
        assert data["started"] <= data["succeeded"]
    else:
        assert data == {"old": True}
    fault = tmp_path / ".local/state/code-chi/tool-faults.log"
    faults = fault.read_text().splitlines() if fault.exists() else []
    assert len(faults) == (0 if success else 1)
    assert all("mirror-overrun" in line for line in faults)
    if mode == "hook":
        with pytest.raises(ProcessLookupError):
            os.kill(int(pidfile.read_text()), 0)
