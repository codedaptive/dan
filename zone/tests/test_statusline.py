# codechi:test zit
"""Cumulative model metrics sent to the status line."""
import json
from io import StringIO
from dan.hooks.metrics import capture


def test_metrics_line(tmp_path, shared_files):
    project = tmp_path / "proj"
    payload = {"model": {"display_name": "Opus"}, "cost": {"total_cost_usd": 1.25},
               "context_window": {"total_input_tokens": 1500, "total_output_tokens": 500},
               "effort": {"level": "high"}, "session_id": "s", "workspace": {"current_dir": str(project)}}
    line = capture(StringIO(json.dumps(payload)), shared_files, shared_files.clock, tmp_path, "/")
    assert line == "[Opus] 2k tok  $1.25"
    assert json.loads(shared_files.read_text(tmp_path / "proj.jsonl"))["raw"] == payload
