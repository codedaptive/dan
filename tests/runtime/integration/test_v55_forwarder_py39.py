# codechi:test zit
import ast
import json
import os
from pathlib import Path
import subprocess

import pytest

from dan.paths.mail_hosts import mail_hosts
from dan.paths.mail_outbox import mail_outbox


def test_forwarder_fault_line_py39(tmp_path):
    python = Path("/usr/bin/python3")
    if not python.is_file():
        pytest.skip("/usr/bin/python3 is unavailable")
    version = subprocess.run([str(python), "-c", "import sys; print(sys.version_info[:2])"],
                             capture_output=True, text=True, check=True)
    if ast.literal_eval(version.stdout) >= (3, 11):
        pytest.skip("/usr/bin/python3 is already Python 3.11+")

    root = Path(__file__).resolve().parents[3]
    outbox = mail_outbox(tmp_path)
    outbox.mkdir(parents=True)
    (outbox / "a.json").write_text(json.dumps({
        "to": "remote", "program": "devlop/bin/codeteam2", "args": ["say", "bad"],
    }))
    hosts = mail_hosts(tmp_path)
    hosts.write_text(json.dumps({
        "machines": {"remote": {"ssh": "example-host"}},
    }))
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    ssh = stubs / "ssh"
    ssh.write_text("#!/bin/sh\nprintf '%s\\n' '-> team sample (FAILED)'\nexit 1\n")
    ssh.chmod(0o755)
    env = dict(os.environ, HOME=str(tmp_path), PATH=f"{stubs}:/usr/bin:/bin", PYTHONNOUSERSITE="1")
    env.pop("PYTHONPATH", None)
    result = subprocess.run([str(python), str(root / "bin/codeteam-mail-forward")], cwd=tmp_path,
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    faults = tmp_path / ".local/state/code-chi/tool-faults.log"
    lines = faults.read_text().splitlines() if faults.exists() else []
    assert len(lines) == 1
    forward_log = tmp_path / ".local/state/codeteam-mail-forward/forward.log"
    assert "fault line not written" not in forward_log.read_text()
    assert "repeated fault not raised" not in forward_log.read_text()
    probe = subprocess.run(
        [str(python), "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
         "from dan.failures.parse_fault_line import parse_fault_line; "
         "record = parse_fault_line(sys.stdin.read()); "
         "print(record.tool, record.reason) if record is not None else print('None')", str(root / "lib")],
        input=lines[0], env=env, capture_output=True, text=True, timeout=30,
    )
    assert probe.returncode == 0, probe.stderr
    assert probe.stdout.strip() == "ccdan mail-forward forward-failed"
