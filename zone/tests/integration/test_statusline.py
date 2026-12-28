# codechi:test zit
"""Cumulative model metrics sent to the status line."""
import json
import os
import subprocess
from io import StringIO
from pathlib import Path

import pytest

from dan.hooks.metrics import capture


def test_metrics_line(tmp_path, shared_files):
    project = tmp_path / "proj"
    payload = {"model": {"display_name": "Opus"}, "cost": {"total_cost_usd": 1.25},
               "context_window": {"total_input_tokens": 1500, "total_output_tokens": 500},
               "effort": {"level": "high"}, "session_id": "s", "workspace": {"current_dir": str(project)}}
    line = capture(StringIO(json.dumps(payload)), shared_files, shared_files.clock, tmp_path, "/")
    assert line == "[Opus] 2k tok  $1.25"
    assert json.loads(shared_files.read_text(tmp_path / "proj.jsonl"))["raw"] == payload


@pytest.mark.parametrize("chosen, expected", [
    pytest.param(None, ".local/state/ccdan/statusline", id="unset"),
    pytest.param("chosen", "chosen", id="set"),
])
def test_statusline_metrics_dir(tmp_path, chosen, expected):
    hook = tmp_path / "proj/.claude/hooks/capture-metrics.sh"
    hook.parent.mkdir(parents=True)
    hook.write_text('#!/bin/bash\nprintf \'%s\' "$CLAUDE_METRICS_DIR"\n')
    hook.chmod(0o755)
    env = {"HOME": str(tmp_path), "CLAUDE_PROJECT_DIR": str(tmp_path / "proj"), "PATH": os.environ["PATH"]}
    if chosen is not None:
        env["CLAUDE_METRICS_DIR"] = str(tmp_path / chosen)
    result = subprocess.run(
        ["/bin/bash", str(Path(__file__).resolve().parents[3] / "bin/codeteam-statusline")],
        input="{}", text=True, capture_output=True, env=env, check=True,
    )
    assert result.stdout == str(tmp_path / expected) + "\n"
