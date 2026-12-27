# codechi:test zit
"""Review records and damaged guard files with the Git and files fakes."""
import errno
from pathlib import Path

import pytest
from dan.paths.fault_log import fault_log_path
from dan.zone.cmd_check import cmd_check
from dan.zone.cmd_grant import cmd_grant
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.guard_file import GUARD_FILE
from dan.zone.guard_run import guard_run
from dan.zone.record_review import record_review
from dan.zone.review_findings import review_findings


def test_record_review_lock_wait(checkout, lock_deadline):
    ports, root = checkout.ports, checkout.root
    guard = Path(ports.git.git_dir(str(root))) / GUARD_FILE
    record_review(root, {"unit": "first", "review": "counted", "verdict": "PASS", "findings": []},
                  zone="zonetool", wo="agent-abc", ports=ports)
    before = ports.files.read_bytes(guard)
    lock_deadline("dan.zone.guards_lock")
    with pytest.raises(OSError) as exc:
        record_review(root, {"unit": "waited", "review": "counted", "verdict": "PASS", "findings": []},
                      zone="zonetool", wo="agent-abc", ports=ports)
    assert exc.value.errno == errno.ETIMEDOUT
    assert "PASS" in str(exc.value) and "waited" in str(exc.value)
    assert ports.files.read_bytes(guard) == before
    assert not ports.files.exists(fault_log_path(ports.files.expanduser("~")))


@pytest.mark.parametrize(
    "review, expected, expected_security",
    [
        pytest.param(
            {
                "unit": "review-unit",
                "review": "counted",
                "verdict": "FAIL",
                "findings": [
                    {
                        "where": "bin/zone-tool:12",
                        "reason": "code-wrong",
                        "kind": "security",
                        "severity": 2,
                        "text": "Security finding",
                    },
                    {
                        "where": "zone/zone_tool/x.py:3",
                        "reason": "comment-false",
                        "kind": None,
                        "severity": None,
                        "text": "False comment",
                    },
                ],
            },
            [
                {
                    "where": "bin/zone-tool:12",
                    "severity": 2,
                    "owner": "zonetool",
                    "text": "Security finding",
                    "wo": "agent-abc",
                    "kind": "security",
                    "reason": "code-wrong",
                },
                {
                    "where": "zone/zone_tool/x.py:3",
                    "severity": None,
                    "owner": "zonetool",
                    "text": "False comment",
                    "wo": "agent-abc",
                    "kind": None,
                    "reason": "comment-false",
                },
            ],
            False,
            id="recorded-review",
        ),
        pytest.param(
            {
                "unit": "review-unit",
                "review": "counted",
                "verdict": "FAIL",
                "findings": [
                    {
                        "where": "bin/zone-tool:7",
                        "reason": "code-wrong",
                        "kind": "security",
                        "severity": 1,
                        "text": "Secret in log",
                    },
                ],
            },
            [
                {
                    "where": "bin/zone-tool:7",
                    "severity": 1,
                    "owner": "zonetool",
                    "text": "Secret in log",
                    "wo": "agent-abc",
                    "kind": "security",
                    "reason": "code-wrong",
                },
            ],
            True,
            id="security-only-review",
        ),
        pytest.param(None, [], None, id="no-review"),
    ],
)
def test_review_findings(checkout, review, expected, expected_security):
    repo, ports = checkout.root, checkout.ports
    if review is not None:
        row = record_review(repo, review, zone="zonetool", wo="agent-abc", ports=ports)
        assert row["security"] == expected_security
    assert review_findings(repo, ports=ports) == expected


@pytest.mark.parametrize(
    "operation, content",
    [
        pytest.param("read", b"not json", id="read-invalid-json"),
        pytest.param("read", b"\xff\xfe{}", id="read-not-utf8"),
        pytest.param("read", b"[]", id="read-not-object"),
        pytest.param("read", b'{"reviews": {}}', id="read-reviews-not-list"),
        pytest.param("read", b'{"reviews": [1]}', id="read-row-not-object"),
        pytest.param("read", b'{"reviews": [{"findings": [1]}]}', id="read-finding-not-object"),
        pytest.param("record", b"not json", id="record-invalid-json"),
        pytest.param("record", b"\xff\xfe{}", id="record-not-utf8"),
        pytest.param("record", b"[]", id="record-not-object"),
        pytest.param("grant", b"not json", id="grant-invalid-json"),
        pytest.param("grant", b"[]", id="grant-not-object"),
        pytest.param("check", b"not json", id="check-invalid-json"),
        pytest.param("check", b"[]", id="check-not-object"),
        pytest.param("guard-run", b"not json", id="guard-run-invalid-json"),
        pytest.param("guard-run", b"[]", id="guard-run-not-object"),
        pytest.param("submit", b"not json", id="submit-invalid-json"),
        pytest.param("submit", b"[]", id="submit-not-object"),
        pytest.param("submit", None, id="submit-unreadable"),
    ],
)
def test_damaged_guard_file(checkout, capsys, operation, content):
    repo, ports = checkout.root, checkout.ports
    invoked = []

    def check(call):
        invoked.append(call)
        pytest.fail("a damaged guard must not run the check")

    ports.proc.programs["sh"] = check
    ports.env.update(ZONE_CHECK="1", ZONE_CHECK_CMD="check")
    guard = repo / ".git/codeteam-test-guards.json"
    if content is None:
        ports.files.ensure_folder(guard)
    else:
        ports.files.write_atomic(guard, content)
    if operation == "submit":
        assert cmd_job_submit(["--class", "dev", "--scope", "zone", "--", "true"], ports=ports) == 5
        out = capsys.readouterr().out
        assert "REFUSED" in out and str(guard) in out
        assert ports.files.info(guard).is_dir if content is None else ports.files.read_bytes(guard) == content
        assert not invoked
        assert not ports.files.exists(ports.queue)
        return
    with pytest.raises(ValueError) as exc:
        if operation == "read":
            review_findings(repo, ports=ports)
        elif operation == "record":
            record_review(repo, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": []},
                                 zone="zonetool", wo="agent-abc", ports=ports)
        elif operation == "grant":
            cmd_grant([str(repo), "one zone", "--reason", "rework"], ports=ports)
        elif operation == "check":
            cmd_check(["zone"], ports=ports)
        else:
            guard_run(repo, "one zone", "tree", False, ports=ports)
    assert str(guard) in str(exc.value)
    if operation != "read":
        assert ports.files.read_bytes(guard) == content
    if operation in ("check", "guard-run"):
        assert not invoked
