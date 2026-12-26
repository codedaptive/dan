# codechi:test zit
import json

import pytest

from dan.buildq.slot.record_exit import record_exit
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("jin,tool,args,code,state", [
    pytest.param(None, None, None, 3, "done", id="positional-exit"),
    pytest.param(2, "ccjin", ["prove"], 4, "broken", id="jin2-prove-exit-four"),
    pytest.param(2, "ccjin", ["run"], 4, "done", id="jin2-run-exit-four"),
    pytest.param(1, "ccjin", ["prove"], 4, "done", id="jin1-prove-exit-four"),
])
def test_record_exit_settles_running_job_done_with_tool_exit(ports, tmp_path, jin, tool, args, code, state):
    job_file = tmp_path / "T.json"
    ports.files.write_atomic(job_file, json.dumps({"ticket": "T", "state": "running", "env": {"KEY": "value"}}))
    if jin is None:
        record_exit(ports, job_file, code)
    else:
        manifest = ports.home / "example.toml"
        ports.files.write_text(manifest, f"[land]\njin = {jin}\n")
        ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
        record_exit(ports, job_file, code, tool=tool, args=args)
    saved = json.loads(ports.files.read_text(job_file))
    assert (saved["state"], saved["exit"]) == (state, code)
    if state == "broken":
        assert saved["reason"] == "ccjin prove exited 4: Jin's setup needs creator"
    path = fault_log_path(ports.home)
    assert not ports.files.exists(path) or not ports.files.read_text(path)
