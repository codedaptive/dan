"""A launch override must detach its runner from the submitting process tree."""
import json
import sys
from pathlib import Path


def test_runner_parent_is_init(cli_repo, root, tmp_path):
    _, env, tool, _ = cli_repo
    runner = tmp_path / "runner"
    runner.write_text(f"""#!{sys.executable}
import fcntl
import json
import os
import time
from pathlib import Path

q = Path(os.environ['CODETEAM_QUEUE_DIR'])
with (q / '.runner.lock').open('w') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    for _ in range(300):
        if os.getppid() == 1:
            break
        time.sleep(0.01)
    (q.parent / 'queue-runner.json').write_text(json.dumps(dict(beat=time.time(), parent=os.getppid())))
    for _ in range(300):
        if (q.parent / 'stop').exists():
            break
        time.sleep(0.05)
""")
    runner.chmod(0o700)
    env.update(CODETEAM_BUILDQ=str(runner), CODETEAM_BUILDQ_LAUNCH=str(root / "zone/tests/fake-launchctl"),
               CODETEAM_BUILDQ_TICK="0.05", ZONE_CHECK="0")
    state = Path(env["CODETEAM_QUEUE_DIR"]).parent
    try:
        result = tool("job", "submit", "--", "true")
        assert result.returncode == 0, result.stderr
        assert json.loads((state / "queue-runner.json").read_text())["parent"] == 1
    finally:
        (state / "stop").touch()
