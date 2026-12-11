"""The pretool hook records request activity for land's live-lead check."""
import json
from pathlib import Path
import shlex
import time

import pytest

from test_zone_guard_run_hook import run_hook
from test_zone_guard_shell_writes import shell_tree


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("case", [
    "bash", "edit", "refresh", "outside", "packages-only", "unwritable",
])
def test_pretool_lead_heartbeat(shell_tree, case):
    _, team, request, env = shell_tree
    records = team / "land/wo"
    records.mkdir(parents=True)
    record = records / "request-one.lead"
    path = request / "zone/schema.json"
    payload = {"session_id": "session-one", "cwd": str(team / "repo"),
               "tool_name": "Edit", "tool_input": {"file_path": str(path)}}
    if case == "bash":
        payload.update(tool_name="Bash", tool_input={"command": f"printf %s {shlex.quote(str(path))}"})
    if case == "outside":
        payload.update(tool_name="Bash", tool_input={"command": "printf %s outside"})
    if case == "packages-only":
        env["CODETEAM_ZONE"] = "."
        (team / "team.toml").write_text('product = "codeteam"\n[[lanes]]\nname = "zone"\npath = "."\n')
    if case == "refresh":
        record.write_text(json.dumps({"session": "session-one", "pid": 1, "since": 1000, "beat": 1000}))
    if case == "unwritable":
        records.chmod(0o555)
    try:
        before = time.time()
        result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env)
        after = time.time()
    finally:
        if case == "unwritable":
            records.chmod(0o755)
    assert result.returncode == 0
    assert result.stderr == ""
    if case in {"outside", "unwritable"}:
        assert list(records.iterdir()) == []
        return
    assert record.is_file()
    data = json.loads(record.read_text())
    assert data["session"] == "session-one"
    assert type(data["pid"]) is int
    assert type(data["since"]) in (int, float)
    assert type(data["beat"]) in (int, float)
    assert before - 1 <= data["beat"] <= after + 1
    if case == "refresh":
        assert data["since"] == 1000
        assert data["beat"] > 1000
