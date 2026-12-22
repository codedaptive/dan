# codechi:test zit
"""A failed step replaces the oldest retained log, including when the limit was exceeded."""
from pathlib import Path
from types import SimpleNamespace

from dan.landing.recheck.results import RECHECK_LOGS_KEPT, keep_recheck_logs
from dan.testing.landing_queue import queue_ports


def test_only_the_newest_logs_are_kept():
    team = SimpleNamespace(dir=Path("/land"))
    folder = team.dir / "recheck-logs"
    ports = queue_ports(folder)
    for i in range(RECHECK_LOGS_KEPT + 2):
        ports.files.write_text(folder / f"old{i:03d}.log", "x")
        ports.clock.sleep(1)
    results = [{"name": "t", "outcome": "FAIL", "seconds": 1, "tail": [], "text": "x"}]
    keep_recheck_logs(team, "f" * 40, results, ports=ports)
    names = set(ports.files.list_folder(folder))
    assert len(names) == RECHECK_LOGS_KEPT and "ffffffffff-t.log" in names
    assert "old000.log" not in names and "old001.log" not in names and "old002.log" not in names
    assert "text" not in results[0]
    assert ports.files.read_text(results[0]["log"]) == "x"


def test_failed_recheck_keeps_only_failing_output_and_named_tests():
    team = SimpleNamespace(dir=Path("/land"))
    ports = queue_ports(team.dir)
    test = "FirstPartyPinnedExchangeTests.authenticatedTransportHeadGatePrecedesBody()"
    text = f"Failing tests:\n\t{test}\n\n** TEST EXECUTE FAILED **\n"
    failed = dict(name="tests A (app)", outcome="FAIL", text=text)
    passed = dict(name="tests B (b)", outcome="PASS", text="ok")
    keep_recheck_logs(team, "730921fee0abcd", [failed, passed], ports=ports)
    assert failed["failing"] == [test]
    assert ports.files.read_text(failed["log"]) == text
    assert "text" not in failed and "text" not in passed and "log" not in passed


def test_missing_registered_checkout_retries_only_its_own_path(monkeypatch):
    from unittest.mock import Mock
    from dan.landing.recheck import results

    team = SimpleNamespace(dir=Path("/land"), repo=Path("/repo"))
    ports = queue_ports(team.dir)
    ports.exclude = Mock()
    git = Mock(side_effect=[SimpleNamespace(returncode=1, stderr="already registered worktree"),
                            SimpleNamespace(returncode=0)])
    monkeypatch.setattr(results, "git", git)
    assert results.itest_checkout(team, "C", ports=ports) == team.dir / "itest"
    assert git.call_count == 2
    git.assert_called_with(ports, team.repo, "worktree", "add", "-f", "--detach", "/land/itest", "C", check=False)
    ports.exclude.assert_called_once_with([team.dir / "itest"])


def test_skipped_step_discards_text_without_creating_a_log():
    team = SimpleNamespace(dir=Path("/land"))
    ports = queue_ports(team.dir)
    rows = [dict(name="skip", outcome="SKIPPED", seconds=1, text="FAILED test_x")]
    keep_recheck_logs(team, "f" * 40, rows, ports=ports)
    assert rows == [dict(name="skip", outcome="SKIPPED", seconds=1)]
    assert not ports.files.exists(team.dir / "recheck-logs")
