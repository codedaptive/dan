# codechi:test zit
"""Each test result opens, extends or closes its findings."""

from dan.landing.recheck.findings import recheck_findings


def test_recheck_findings_transitions():
    cases = [
        ("transitions", [{"name": "new", "result": "fail"}, {"name": "old", "result": "hung"},
                         {"name": "fixed", "result": "pass"}, {"name": "new", "result": "fail"},
                         {"name": "old", "result": "fail"}],
         [{"id": "f#1", "test": "old"}, {"id": "f#2", "test": "fixed"}, {"id": "f#3", "test": "absent"}],
         {"open": ["new"], "add": ["f#1"], "close": ["f#2"]}),
        ("skipped-existing", [{"name": "old", "result": "skipped"}], [{"id": "f#1", "test": "old"}],
         {"open": [], "add": [], "close": []}),
        ("skipped-new", [{"name": "new", "result": "skipped"}], [], {"open": [], "add": [], "close": []}),
    ]
    failed = []
    for name, tests, fixes, expected in cases:
        actual = recheck_findings(tests, fixes)
        if actual != expected:
            failed.append(name)
            print(f"  FAIL {name}: {actual!r} != {expected!r}")
        else:
            print(f"  PASS {name}")
    assert not failed, f"failed rows: {failed}"
