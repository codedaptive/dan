# codechi:test zit
import json
import os
from pathlib import Path

import pytest

from test_zone_guard_run_hook import run_hook


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("record,session,action,expected,existing,reason", [
    pytest.param("directory", "zone", "edit", 2, False, None, id="directory-lane-edit"),
    pytest.param(b"\xff", "zone", "edit", 2, False, None, id="non-utf8-lane-edit"),
    pytest.param(b"{broken", "zone", "edit", 2, False, None, id="invalid-json-lane-edit"),
    pytest.param(b"{broken", "zone", "edit", 2, True, None, id="invalid-json-lane-edit-existing"),
    pytest.param(b"[]", "zone", "edit", 2, False, None, id="non-object-lane-edit"),
    pytest.param(b'{"zone":"zone"}', "zone", "edit", 2, False, None, id="missing-kind-lane-edit"),
    pytest.param(b'{"kind":"other","zone":"zone"}', "zone", "edit", 2, False, None, id="invalid-kind-lane-edit"),
    pytest.param(b'{"kind":"request"}', "zone", "edit", 2, False, None, id="missing-zone-lane-edit"),
    pytest.param(b'{"kind":"request","zone":null}', "zone", "edit", 2, False, "it names no zone", id="null-zone-lane-edit"),
    pytest.param(b'{"kind":"request","zone":"zone","work_order_paths":[1]}', "zone", "edit", 2, False,
                 "work_order_paths holds a non-string", id="bad-path-list-lane-edit"),
    pytest.param(b"{broken", "zone", "write", 2, False, None, id="invalid-json-lane-write"),
    pytest.param(b"{broken", "zone", "read", 2, False, None, id="invalid-json-lane-read"),
    pytest.param(b"{broken", "orc", "edit", 2, False, None, id="invalid-json-staff-edit"),
    pytest.param(b"{broken", "orc", "write", 2, False, None, id="invalid-json-staff-write"),
    pytest.param("missing", "zone", "edit", 0, False, None, id="missing-lane-edit"),
    pytest.param("missing", "zone", "write", 0, False, None, id="missing-lane-write"),
    pytest.param(b'{"kind":"request","zone":"zone"}', "zone", "edit", 0, False, None, id="good-lane-edit"),
    pytest.param(b'{"kind":"request","zone":"zone"}', "zone", "write", 0, False, None, id="good-lane-write"),
])
def test_pretool_wuji_record(tmp_path, record, session, action, expected, existing, reason):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    folder = team / "wo/zone/request-one"
    folder.mkdir(parents=True)
    gitdir = team / "request-git"
    gitdir.mkdir()
    (folder / ".git").write_text(f"gitdir: {gitdir}\n")
    record_path = gitdir / "wuji-folder.json"
    if record == "directory":
        record_path.mkdir()
    elif record != "missing":
        record_path.write_bytes(record)
    manifest = team / "team.toml"
    manifest.write_text(
        'product = "codeteam"\n[land]\nhistory = "ccwuji"\n'
        '[[lanes]]\nname = "zone"\npath = "zone"\n'
        '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n'
        '[[assistants]]\nname = "Designer"\nrole = "designer"\nagent = "repo-designer"\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": session})
    if session == "zone":
        env.update({"CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                    "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone"})
    target = folder / "a.py"
    if existing:
        target.write_text("existing\n")
    if action == "edit":
        tool, tool_input = "Edit", {"file_path": str(target)}
    else:
        command = f"echo x > {target}" if action == "write" else "cat a.py"
        tool, tool_input = "Bash", {"command": command}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(folder)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=folder,
                      configure=lambda ctx: ctx.ports.git.init(str(folder)))
    assert result.returncode == expected
    if expected == 2:
        assert "wuji-folder.json" in result.stderr
        assert "cut" in result.stderr.lower()
    if reason is not None:
        assert reason in result.stderr
