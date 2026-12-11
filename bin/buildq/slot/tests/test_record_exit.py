import json

from buildq.slot.record_exit import record_exit


def test_record_exit_settles_running_job_done_with_tool_exit(tmp_path):
    job_file = tmp_path / "T.json"
    job_file.write_text(json.dumps({"ticket": "T", "state": "running", "env": {"KEY": "value"}}))
    record_exit(job_file, 3)
    saved = json.loads(job_file.read_text())
    assert (saved["state"], saved["exit"]) == ("done", 3)
