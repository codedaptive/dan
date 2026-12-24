# codechi:test zit
"""The pretool hook records request activity for land's live-lead check."""
from dan.paths.env_name import env_name
import json
from pathlib import Path
import shlex

import pytest




HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("case", [
    "bash", "edit", "refresh", "outside", "packages-only", "unwritable",
])
def test_pretool_lead_heartbeat(request_tree, case):
    tree = request_tree
    team, request, env, files = tree.team, tree.root, tree.env, tree.files
    records = team / "land/wo"
    files.ensure_folder(records)
    record = records / "request-one.lead"
    path = request / "zone/schema.json"
    payload = {"session_id": "session-one", "cwd": str(team / "repo"),
               "tool_name": "Edit", "tool_input": {"file_path": str(path)}}
    if case == "bash":
        payload.update(tool_name="Bash", tool_input={"command": f"printf %s {shlex.quote(str(path))}"})
    if case == "outside":
        payload.update(tool_name="Bash", tool_input={"command": "printf %s outside"})
    if case == "packages-only":
        env[env_name('CODETEAM_ZONE')] = "."
        files.write(team / "team.toml", 'product = "codeteam"\n[[lanes]]\nname = "zone"\npath = "."\n')
    if case == "refresh":
        files.write(record, json.dumps({"session": "session-one", "pid": 1, "since": 1000, "beat": 1000}))
    if case == "unwritable":
        files.read_only.add(records)
    tree.ports.clock.sleep(2000)
    before = tree.ports.clock.now()
    result = tree.event("pretool", payload)
    after = tree.ports.clock.now()
    assert result.returncode == 0
    assert result.stderr == ""
    if case in {"outside", "unwritable"}:
        assert files.list_folder(records) == []
        return
    assert files.info(record).is_file
    data = json.loads(files.read_text(record))
    assert data["session"] == "session-one"
    assert type(data["pid"]) is int
    assert type(data["since"]) in (int, float)
    assert type(data["beat"]) in (int, float)
    assert before - 1 <= data["beat"] <= after + 1
    if case == "refresh":
        assert data["since"] == 1000
        assert data["beat"] > 1000
