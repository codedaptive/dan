"""Whether a failed test-one run failed only because its filter left planned file legs with no test (ran_no_test).

Reads the leg lines that share/codeteam_run_planned.py's run_planned prints: `FAIL <files> (exit <n>, ran no test,
<s> s)` for a planned pytest file leg a -k or -m filter deselected to none, and `FAIL <label> (exit <n>, <s> s)` for
a leg that failed for another reason. A run whose only failures are the first kind proved nothing, so zone-tool
records it as FAIL with this reason rather than the bare exit (run_planned's 6, which make turns into 2)."""
import re as _re

NO_RUN_LEG = _re.compile(r"^FAIL (.+) \(exit -?\d+, ran no test, [\d.]+ s\)$")
# The seconds follow the exit directly, so a no-run line (", ran no test," between them) never matches.
FAILED_LEG = _re.compile(r"^FAIL .+ \(exit -?\d+, [\d.]+ s\)$")


def ran_no_test(lines: list[str]) -> str | None:
    """`ran no test: <files>` (the files of every no-run leg line, space-joined, in order) when the lines hold at
    least one no-run leg line and no other failed leg line; else None."""
    if any(FAILED_LEG.match(line) for line in lines):
        return None
    files = [m.group(1) for m in map(NO_RUN_LEG.match, lines) if m]
    return f"ran no test: {' '.join(files)}" if files else None
