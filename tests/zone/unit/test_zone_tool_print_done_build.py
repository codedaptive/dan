# codechi:test zit
"""The landing tool reads print_done's timing lines with dan.timefmt.ran and dan.timefmt.build_seconds."""
import json

import pytest
from dan.zone.print_done import print_done


@pytest.fixture
def print_job(tmp_path, zone_ports):
    def prepare(record, answered):
        path = tmp_path / "record.json"
        if record == "unreadable":
            zone_ports.files.ensure_folder(path)
        elif record == "invalid_json":
            zone_ports.files.write_atomic(path, "{")
        elif record == "no_field":
            zone_ports.files.write_atomic(path, json.dumps({"result": "PASS"}))
        elif record == "nonnumeric":
            zone_ports.files.write_atomic(path, json.dumps({"build_seconds": "12"}))
        elif record != "missing":
            zone_ports.files.write_atomic(path, json.dumps({"build_seconds": record}))
        return {
            "ticket": "job-1",
            "submitted": 100.0,
            "started": 400.4,
            "finished": 402.0,
            "exit": 0,
            "result": "PASS",
            "record": str(path),
            "answered": answered,
        }

    return prepare


@pytest.mark.parametrize("record,answered,build", [
    (12.6, False, "13"),
    (0, False, "0"),
    ("missing", False, None),
    ("unreadable", False, None),
    ("invalid_json", False, None),
    ("no_field", False, None),
    ("nonnumeric", False, None),
    (12.6, True, None),
], ids=["rounded", "zero", "missing", "unreadable", "invalid-json", "no-field", "nonnumeric", "answered"])
def test_print_done(record, answered, build, print_job, zone_ports, tmp_path, capsys):
    job = print_job(record, answered)
    print_done(tmp_path, job, ports=zone_ports)
    if answered:
        expected = [f"zone-test: PASS (exit 0); answered from record {job['record']}"]
    else:
        part = "" if build is None else f", build {build} s"
        expected = [f"zone-tool: queued 300 s, ran 2 s (job job-1{part})",
                    f"zone-test: PASS (exit 0); record {job['record']}"]
    assert capsys.readouterr().out.splitlines() == expected
