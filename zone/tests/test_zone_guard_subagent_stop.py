# codechi:test zut
import json

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.main import main
from dan.model.process import Result
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("padding,expected", [
    pytest.param(299900, ["/work/request"], id="cwd-inside-tail"),
    pytest.param(300000, [], id="cwd-outside-tail"),
])
def test_mode_subagent_stop(padding, expected):
    ctx = Session(**hook_inputs(
        {"CODETEAM_SESSION": "hooks", "CODETEAM_SWT": "/work/lane", "CODETEAM_ZONE": "hooks"},
        json.dumps({"agent_transcript_path": "/transcript.jsonl"}),
    ))
    files = ctx.ports.files
    files.ensure_folder("/work/request")
    files.ensure_folder("/git/request")
    files.write_text("/work/request/.git", "gitdir: /git/request\n")
    files.write_text("/git/request/wuji-folder.json", '{"kind":"request","zone":"hooks"}')
    files.write_text("/transcript.jsonl", json.dumps({"cwd": "/work/request"}) + "\n" + "x" * padding + "\n")
    ctx.ports.proc.programs["python3"] = lambda invocation: (0, Result(0))

    main(ctx, "subagent-stop")

    assert [process.invocation.cwd for process in ctx.ports.proc.processes.values()] == expected
