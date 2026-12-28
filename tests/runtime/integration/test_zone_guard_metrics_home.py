# codechi:test zit
import json
import os
import subprocess
from pathlib import Path

import pytest

from dan.testing.home_root_clean import assert_home_root_clean
from dan.testing.hooks import INHERITED_PREFIXES


ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("case", [
    pytest.param("fresh", id="fresh"),
    pytest.param("no-write", id="no-write"),
    pytest.param("configured", id="configured"),
    pytest.param("unknown-user", id="unknown-user"),
])
def test_capture_metrics_home(case, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    new = home / ".local/state/ccdan/statusline"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CLAUDE_", "CODETEAM_", "PYTHON"))}
    env["HOME"] = str(home)
    if case == "configured":
        env["CLAUDE_METRICS_DIR"] = "~/metrics"
    if case == "unknown-user":
        env["CLAUDE_METRICS_DIR"] = "~nosuchuser/m"

    result = subprocess.run(
        ["/opt/homebrew/bin/python3", "-ES", "-X", "lazy_imports=all",
         str(ROOT / "bin/hook-capture-metrics.py")],
        input=("not json" if case == "no-write" else
               json.dumps({"session_id": "test", "workspace": {"current_dir": str(home / "proj")}})),
        text=True, capture_output=True, cwd=home, env=env,
    )

    assert result.returncode == 0, result.stderr
    if case == "no-write":
        assert result.stdout == "\n"
        assert not new.exists()
        assert not (home / "devlop").exists()
    else:
        assert result.stdout.startswith("[")
        assert result.stdout.endswith("tok  $0.00\n")
        if case in ("configured", "unknown-user"):
            assert not new.exists()
        folder = {"configured": home / "metrics", "unknown-user": home / "~nosuchuser" / "m"}.get(case, new)
        record = folder / "proj.jsonl"
        assert record.is_file()
        assert json.loads(record.read_text())["session_id"] == "test"
        if case == "fresh":
            assert not (home / "devlop").exists()
    assert_home_root_clean(home, set_up=())
