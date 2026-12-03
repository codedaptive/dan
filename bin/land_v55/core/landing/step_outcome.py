# step_outcome: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def step_outcome(rc: int, text: str) -> str:
    # Nested zone-tool stderr can leak into the output, so use the last recognized HUNG, PASS, FAIL or BROKEN
    # verdict as the outer verdict rather than treating an earlier nested HUNG as decisive.
    last_verdict = None
    for line in text.splitlines():
        verdict = re.match(r"zone-test: (HUNG(?=$|:| \()|(?:PASS|FAIL|BROKEN)(?=$|[ :(]))", line.strip())
        if verdict:
            last_verdict = verdict[1]
    if rc == 124 or last_verdict == "HUNG":
        return "HUNG"
    if rc == 8:  # zone-tool: no check to run
        return "SKIPPED"
    return "PASS" if rc == 0 or records_pass(text) else "FAIL"
