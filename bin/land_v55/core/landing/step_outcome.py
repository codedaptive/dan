# step_outcome: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def step_outcome(rc: int, text: str) -> str:
    # Nested zone-tool stderr can leak into the output, so the last recognized verdict line is the outer verdict,
    # rather than an earlier nested HUNG. Only HUNG and SKIPPED are decided by it; PASS and FAIL come from rc and
    # records_pass.
    last_verdict = None
    for line in text.splitlines():
        verdict = re.match(r"zone-test: (HUNG(?=$|:| \()|(?:PASS|FAIL|BROKEN|SKIPPED)(?=$|[ :(]))", line.strip())
        if verdict:
            last_verdict = verdict[1]
    if rc == 124 or last_verdict == "HUNG":
        return "HUNG"
    # zone-tool exits 8 when there is no check to run, and make turns that into 2, so the SKIPPED line zone-tool
    # prints when submit exits 8 stands in for it (zonetool #24683, pending on main; today zone-tool prints
    # `zone-test: BROKEN (exit 8)`). rc 0 stays PASS whatever SKIPPED lines the text holds.
    # SKIPPED is only ever the outer verdict (no check ran at that level), so no nested FAIL can come before it.
    if rc == 8 or (rc != 0 and last_verdict == "SKIPPED"):
        return "SKIPPED"
    return "PASS" if rc == 0 or records_pass(text) else "FAIL"
