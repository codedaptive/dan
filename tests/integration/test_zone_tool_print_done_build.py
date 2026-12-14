"""The landing tool reads print_done's timing lines with dan.timefmt.ran and dan.timefmt.build_seconds."""
import pytest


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
def test_print_done(record, answered, build, print_job, print_done, tmp_path, capsys):
    job = print_job(record, answered)
    print_done(tmp_path, job)
    if answered:
        expected = [f"zone-test: PASS (exit 0); answered from record {job['record']}"]
    else:
        part = "" if build is None else f", build {build} s"
        expected = [f"zone-tool: queued 300 s, ran 2 s (job job-1{part})",
                    f"zone-test: PASS (exit 0); record {job['record']}"]
    assert capsys.readouterr().out.splitlines() == expected
