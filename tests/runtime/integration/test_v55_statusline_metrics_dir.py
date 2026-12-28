# codechi:test rit
import os
import subprocess
from pathlib import Path

import pytest

from dan.paths.metrics_dir import metrics_dir

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("given, expect", [
    (None, lambda env, home: str(home / ".local/state/ccdan/statusline")),
    ("~/given-metrics", lambda env, home: "~/given-metrics"),
    (None, lambda env, home: str(metrics_dir(env, home))),
], ids=["unset", "explicit", "pin"])
def test_statusline_metrics_dir(tmp_path: Path, given: str | None, expect) -> None:
    home = tmp_path / "home"
    project = tmp_path / "project"
    hook = project / ".claude/hooks/capture-metrics.sh"
    hook.parent.mkdir(parents=True)
    hook.write_text('#!/bin/bash\nprintf \'%s\' "$CLAUDE_METRICS_DIR"\n')
    hook.chmod(0o755)
    env = os.environ.copy()
    env.pop("CLAUDE_METRICS_DIR", None)
    env.update(HOME=str(home), CLAUDE_PROJECT_DIR=str(project))
    if given is not None:
        env["CLAUDE_METRICS_DIR"] = given
    assert subprocess.run(
        ["/bin/bash", str(ROOT / "bin/codeteam-statusline")],
        input="{}", text=True, capture_output=True, check=True, cwd=tmp_path, env=env,
    ).stdout == expect(env, home) + "\n"
