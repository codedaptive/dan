# codechi:test zit
import json

from dan.buildq.slot.record_exit import record_exit


def test_record_exit_settles_running_job_done_with_tool_exit(ports, tmp_path):
    job_file = tmp_path / "T.json"
    ports.files.write_atomic(job_file, json.dumps({"ticket": "T", "state": "running", "env": {"KEY": "value"}}))
    record_exit(ports, job_file, 3)
    saved = json.loads(ports.files.read_text(job_file))
    assert (saved["state"], saved["exit"]) == ("done", 3)
