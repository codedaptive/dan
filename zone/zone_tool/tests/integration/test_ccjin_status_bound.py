import fcntl
import json
import os
import signal
import subprocess
import time
from pathlib import Path

import pytest


_FAKE_CCJIN = '''#!/usr/bin/env python3
import os
import subprocess
import sys
from pathlib import Path

if sys.argv[1:] != ["status", "--level", "unit", "pkg", "--json"]:
    raise SystemExit(f"unexpected ccjin arguments: {sys.argv[1:]}")
child = subprocess.Popen(["sleep", "600"])
Path(os.environ["FAKE_PIDS"]).write_text(f"{os.getpid()} {child.pid}")
child.wait()
'''


@pytest.mark.parametrize("fake_jin_team", [pytest.param(_FAKE_CCJIN, id="hanging-status")],
                         indirect=True)
def test_job_submit_queues_when_ccjin_status_hangs(fake_jin_team, tmp_path, root):
    tool, _ = fake_jin_team
    pids = tmp_path / "pids"
    tool.env.update(CODETEAM_CCJIN_STATUS_WAIT="1", FAKE_PIDS=str(pids))
    queue = Path(tool.env["CODETEAM_QUEUE_DIR"])
    queue.mkdir()
    (queue.parent / "queue-runner.json").write_text(json.dumps({"beat": time.time()}))
    command = [str(root / "bin/zone-tool"), "job", "submit", "--class", "dev", "--", "true"]
    with (queue / ".runner.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        proc = subprocess.Popen(command, cwd=tool.repo, env=tool.env, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            try:
                stdout, stderr = proc.communicate(timeout=15)
            except subprocess.TimeoutExpired:
                pytest.fail("job submit did not return and queue the job")
            assert proc.returncode == 0, stdout + stderr
            assert "ccjin status did not answer within 1 s\n" in stderr
            ticket = stdout.strip().splitlines()[-1]
            job = json.loads((queue / f"{ticket}.json").read_text())
            assert job["ticket"] == ticket
            assert job["state"] == "queued"
            deadline = time.monotonic() + 5
            while not pids.exists():
                assert time.monotonic() < deadline, "ccjin did not write its pid file"
                time.sleep(0.05)
            for pid in map(int, pids.read_text().split()):
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    pytest.fail(f"ccjin process {pid} was killed by job submit")
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            if pids.exists():
                for pid in map(int, pids.read_text().split()):
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
