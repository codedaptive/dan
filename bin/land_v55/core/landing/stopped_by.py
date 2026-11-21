# stopped_by: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stopped_by(outcome: str, text: str) -> str | None:
    """What stopped a step that did not pass, when its output says it was the machine: "disk" or "cache". A cache
    error beside a test run that finished (TESTS_RAN) is not the stop: the tests failed (D443). Only Stage 2 reads
    this (stage2_steps); the outcome itself stays PASS, FAIL or HUNG, which Stages 5 and 6 judge by."""
    if outcome == "PASS":
        return None
    return next((kind for kind, said in STOPS
                 if said.search(text) and not (kind == "cache" and TESTS_RAN.search(text))), None)
