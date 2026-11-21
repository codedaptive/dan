# records_pass: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def records_pass(text):
    """True when the step's output names zone-test records and every one of them is a PASS (#1981: codegraph's gate
    marked three zones FAIL whose zone-test runs each ended PASS with a record, at load ~100)."""
    recs = re.findall(r"zone-test: (PASS|FAIL) \(exit \d+\); record (\S+\.json)", text)
    if not recs or any(r != "PASS" for r, _ in recs):
        return False
    # Nothing may have failed after the last record (Kong F-1: an `A && B` step whose B died before its record).
    after = text[text.rfind("; record "):].split("\n", 1)[1] if "\n" in text[text.rfind("; record "):] else ""
    if after.strip():
        return False                    # only blank lines may follow the last record (Kong F-4)
    for _, path in recs:
        try:
            if json.loads(Path(path).read_text()).get("result") != "PASS":
                return False
        except (OSError, ValueError):
            return False
    return True
