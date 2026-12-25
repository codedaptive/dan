# codechi:test zut
import pytest

from dan.landing.landing.pre_test_stop import pre_test_stop


@pytest.mark.parametrize("outcome,rc,text,expected", [
    pytest.param("HUNG", 124, "zone-test: HUNG: no output for 900 s; stopped the run and every process under it",
                 ("exit 124",), id="watchdog-timeout"),
    pytest.param("HUNG", 2, "", (), id="watchdog-hung"),
    pytest.param("FAIL", -9, "", ("exit -9", "SIGKILL"), id="signal-kill"),
    pytest.param("FAIL", 137, "", ("exit 137", "SIGKILL"), id="shell-signal-kill"),
    pytest.param("FAIL", 143, "", ("exit 143", "SIGTERM"), id="shell-signal-term"),
    pytest.param("FAIL", -15, "", ("exit -15", "SIGTERM"), id="signal-term"),
    pytest.param("FAIL", 2, "zone-test: FAIL (exit -9, killed by SIGKILL); record /r.json",
                 ("exit -9", "SIGKILL"), id="summary-signal"),
    pytest.param("FAIL", 2, "zone-test: FAIL (exit 1); record /a.json\n"
                 "zone-test: FAIL (exit 124); record /b.json", ("exit 124",), id="last-summary-stop"),
    pytest.param("FAIL", 2, "zone-test: FAIL (exit -9); record /a.json\n"
                 "zone-test: FAIL (exit 1); record /b.json", None, id="last-summary-not-stop"),
    pytest.param("FAIL", 137, "==== 1 failed, 30 passed in 1.23s ====", None, id="pytest-ran"),
    pytest.param("FAIL", 137, "test result: FAILED. 3 passed; 1 failed; 0 ignored", None, id="cargo-ran"),
    pytest.param("FAIL", 137, "Executed 12 tests, with 1 failure in 0.512 seconds", None, id="xctest-ran"),
    pytest.param("FAIL", 137, "Test run with 3 tests in 1 suite failed after 1 seconds", None, id="swift-ran"),
    pytest.param("FAIL", 1, "", None, id="ordinary-failure"),
    pytest.param("FAIL", 2, "zone-test: FAIL (exit 1); record /r.json", None, id="ordinary-summary"),
    pytest.param("PASS", 0, "", None, id="pass"),
    pytest.param("REFUSED", 5, "", None, id="refused"),
    pytest.param("SKIPPED", 124, "", None, id="skipped"),
    pytest.param("HUNG", 124, "==== 1 failed, 30 passed in 1.23s ====", None, id="hung-after-tests"),
])
def test_pre_test_stop(outcome, rc, text, expected):
    reason = pre_test_stop(outcome, rc, text)
    if expected is None:
        assert reason is None
    else:
        assert reason is not None
        assert all(token in reason for token in expected)
