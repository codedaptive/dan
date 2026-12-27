# codechi:test zit
"""Exact decisions and both output streams of the pre-move shell cases at 2c57c60e3."""
import json
import time
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.main import main
from dan.testing.hooks import decision_rows, hook_inputs, populate


def cases(pattern="*.json"):
    for name, setup, row in decision_rows(pattern):
        yield pytest.param(setup, row, id=name)


@pytest.mark.parametrize("setup,row", list(cases()))
def test_zone_decision(setup, row):
    ctx = Session(**hook_inputs(setup["env"], json.dumps(row["event"])))
    files, git = ctx.ports.files, ctx.ports.git
    ctx.ports.clock.sleep(123)
    populate(files, setup["folders"], setup["files"], setup["links"])
    for repo, tracked in setup["tracked"].items():
        files.ensure_folder(Path(repo) / ".git")
        git.init(repo)
        git.working(repo).index.update({name: b"" for name in tracked})
    for key, value in row.get("git_config", {}).items():
        git.set_config(row["event"]["cwd"], key, value)
    status = 0
    try:
        main(ctx, row["mode"])
    except SystemExit as error:
        status = error.code
    clock = time.strftime("%H:%M", time.localtime(ctx.ports.clock.now()))
    assert (status, ctx.stdout.getvalue()) == (row["exit"], row["stdout"].replace("{clock}", clock))
    if "stderr_contains" in row:
        assert row["stderr_contains"] in ctx.stderr.getvalue()
    else:
        assert ctx.stderr.getvalue() == row["stderr"]
    if row["mode"] == "context":
        state = json.loads(files.read_text(ctx.CONTEXT_STATE))
        assert state == {"session": row["event"]["session_id"], "prompted": 123.0, "at": 150000}
    if files.exists(ctx.LOG):
        assert "error_fail_open" not in files.read_text(ctx.LOG)
