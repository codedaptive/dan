# codechi:test zut
import pytest

from dan.testsel.records import record_paths


@pytest.mark.parametrize("text, expected", [
    ("zone-test: PASS (exit 0); record /p/.test-record-a.json\n"
     "zone-test: FAIL (exit 1); record /p/.test-record-b.json\n"
     "zone-test: HUNG (exit 124); record /p/.test-record-c.json\n"
     "zone-test: BROKEN (exit 3); record /p/.test-record-d.json\n"
     "zone-test: PASS (exit 0); record /p/.test-record-a.json\n",
     ["/p/.test-record-a.json", "/p/.test-record-b.json", "/p/.test-record-c.json", "/p/.test-record-d.json"]),
    ("log: record /p/.test-record-a.json\nall passed\n", []),
    ("zone-test: FAIL (exit -9, killed by SIGKILL); record /p/.test-record-e.json",
     ["/p/.test-record-e.json"]),
    ("zone-test: FAIL (exit unknown, the runner adopted the job after a restart and could not collect its exit); "
     "record /p/.test-record-f.json", ["/p/.test-record-f.json"]),
    ("zone-test: FAIL (exit unknown, the codeteam-slot process ended without recording the tool's exit "
     "(killed by SIGKILL, or its pid was reused)); record /p/.test-record-g.json", ["/p/.test-record-g.json"]),
    ("zone-test: REFUSED (exit 5); record /p/.test-record-h.json\n", ["/p/.test-record-h.json"]),
    ("zone-test: REFUSED: the type-check failed; fix it, then run again\n", []),
    ("zone-test: NO TESTS (exit 0); record /p/.test-record-i.json\n", ["/p/.test-record-i.json"]),
], ids=["ordered-deduplicated", "not-summary", "killed-job", "adopted-job-unknown-exit", "slot-gone-parentheses",
        "refused-record", "refused-guard-no-record", "no-tests-record"])
def test_record_paths(text, expected):
    assert record_paths(text) == expected
