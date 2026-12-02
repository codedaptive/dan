# records_pass: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# A group with no tests records NO TESTS and fails nothing, as zone-tool's test-status already counts it, so it passes
# like PASS.
_PASSING = ("PASS", "NO TESTS")


def records_pass(text):
    """True when the step's output names zone-test records, every summary line is a PASS or NO TESTS whose record
    file says PASS or NO TESTS, and only blank lines follow the last summary line. A summary line has the shape
    `zone-test: <verdict> (exit <N, or N with a reason such as "-9, killed by SIGKILL", or "unknown, cancelled">);
    record <path>`, or `...); answered from record <path>` for a run answered from its record. A line of any
    verdict counts (uppercase words such as TIMEOUT), so one that is neither PASS nor NO TESTS fails the step (#1981:
    codegraph's gate marked three zones FAIL whose zone-test runs each ended PASS)."""
    recs = list(re.finditer(r"zone-test: ([A-Z]+(?: [A-Z]+)*) \(exit [^)\n]*\); (?:answered from )?record (\S+)",
                            text))
    if not recs or any(m.group(1) not in _PASSING for m in recs):
        return False
    # Nothing may have failed after the last record (Kong F-1: an `A && B` step whose B died before its record).
    if text[recs[-1].end():].strip():
        return False
    for m in recs:
        try:
            if json.loads(Path(m.group(2)).read_text()).get("result") not in _PASSING:
                return False
        except (OSError, ValueError):
            return False
    return True
