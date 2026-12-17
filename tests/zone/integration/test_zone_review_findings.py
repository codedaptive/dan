# codechi:test zit
"""Guard updates preserve independent writers and refuse lock indirection."""
import pytest
from dan.model.process import Result
from dan.zone.cmd_check import cmd_check
from dan.zone.guard_file import GUARD_FILE
from dan.zone.record_review import record_review
from dan.zone.review_findings import review_findings


def record(repo, where):
    return record_review(repo.root, {"unit": "u", "review": "counted", "verdict": "FAIL",
        "findings": [{"where": where, "reason": "code-wrong", "text": where}]},
        zone="zonetool", wo="agent-abc", ports=repo.ports)


def test_missing_folder_has_no_findings(zone_ports, tmp_path):
    assert review_findings(tmp_path / "gone", ports=zone_ports) == []


def test_interleaved_reviews_survive_check(checkout):
    def checker(call):
        record(checkout, "during")
        return 0, Result(0)
    checkout.ports.env["ZONE_CHECK_CMD"] = "lint"
    checkout.ports.proc.programs["sh"] = checker
    record(checkout, "before")
    assert checkout.run(cmd_check, "pk/A").returncode == 0
    rows = review_findings(checkout.root, ports=checkout.ports)
    assert [row["where"] for row in rows] == ["before", "during"]


@pytest.mark.parametrize("lock", [False, True])
def test_symlink_is_never_a_write_target(checkout, lock):
    name = GUARD_FILE + ".lock" if lock else "codeteam-test-guards.tmp"
    victim = checkout.root / "victim"
    checkout.files.symlink(checkout.root / ".git" / name, victim)
    if lock:
        with pytest.raises(OSError):
            record(checkout, "blocked")
    else:
        record(checkout, "saved")
        assert not checkout.files.is_link(checkout.root / ".git" / GUARD_FILE)
    assert not checkout.files.exists(victim)
