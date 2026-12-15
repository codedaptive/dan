import json
import re
from pathlib import Path

from dan.failures.integration import step_failed
from dan.ports.landing import LandingPorts

# A group with no tests records NO TESTS and fails nothing, as zone-tool's test-status already counts it, so it passes
# like PASS.
_PASSING = ("PASS", "NO TESTS")


def records_pass(ports: LandingPorts, text):
    """True when the step's output names zone-test records, every summary line is a PASS or NO TESTS whose record
    file says PASS or NO TESTS, and only blank lines follow the last summary line. A summary line has the shape
    `zone-test: <verdict> (exit <N, or N with a reason such as "-9, killed by SIGKILL", or "unknown, cancelled">);
    record <path>`, or `...); answered from record <path>` for a run answered from its record. A line of any
    verdict counts (uppercase words such as TIMEOUT), so one that is neither PASS nor NO TESTS fails the step (#1981:
    codegraph's gate marked three zones FAIL whose zone-test runs each ended PASS)."""
    recs = list(re.finditer(r"zone-test: ([A-Z]+(?: [A-Z]+)*) \(exit [^)\n]*\); (?:answered from )?record (\S+)", text))
    if not recs or any(m.group(1) not in _PASSING for m in recs):
        return False
    # Nothing may have failed after the last record (Kong F-1: an `A && B` step whose B died before its record).
    if text[recs[-1].end() :].strip():
        return False
    for m in recs:
        try:
            if json.loads(ports.files.read_text(Path(m.group(2)))).get("result") not in _PASSING:
                return False
        except (OSError, ValueError):
            return False
    return True


# What stops a step that is the machine, not its tests, in the order they are judged: a full disk, as each tool
# says it (the C library's words for git, the shell and Swift, Python's [Errno 28], Rust's (os error 28), the
# errno's name; Orc-Moot #4108, D402), then an error from Xcode's shared compile cache, which a full disk can cause:
# a tagged error ("cannot create CAS filesystem ... [#CompilationCaching]", Orc-Moot #4125), a stored result that
# cannot be read back or replaced ("CAS error: unsupported compile result schema found", "failed to update cache: cache
# poisoned for ...", Orc-Moot #4138) (D406).
STOPS = (
    ("disk", re.compile(r"No space left on device|\[Errno 28\]|\(os error 28\)|\bENOSPC\b")),
    (
        "cache",
        re.compile(r"error: (?:[^\n]*\[#CompilationCaching\]|failed to update cache: cache poisoned|CAS error:)"),
    ),
)
# A test run that finished prints its summary: Swift Testing's "Test run with N tests ... passed/failed", XCTest's
# "Executed N tests" (N at least 1: xcodebuild prints 0 for a bundle of Swift Testing tests), cargo's "test result:",
# pytest's "N failed ... in Ns". Its failures are the tests', whatever the compile cache said while it built (Orc-Moot
# #4239, D443: two "cache poisoned" lines, then 1409 tests ran and two failed). xcodebuild's "** TEST FAILED **" is
# no such line: it prints it when the build fails too.
TESTS_RAN = re.compile(
    r"Test run with \d+ tests?\b[^\n]* (?:passed|failed)|Executed [1-9]\d* tests?, with \d+ failures?"
    r"|^test result: |\b\d+ (?:passed|failed)\b[^\n]* in [\d.]+s",
    re.M,
)


# zone-tool's line before a queue job's summary (print_done): how long the job waited for the build queue (D433).
QUEUED = re.compile(r"^zone-tool: queued (\d+) s, ran \d+ s \(job [^)\n]+\)\nzone-test: ", re.M)


def queued_seconds(text: str) -> int | None:
    """How long a step's zone-tool jobs waited in the build queue, summed, from the line each prints just before its
    summary; None when the step ran no queue job. A step's recorded seconds include this wait (#4212)."""
    waits = QUEUED.findall(text)
    return sum(int(wait) for wait in waits) if waits else None


def stopped_by(outcome: str, text: str) -> str | None:
    """What stopped a failed step (step_failed), when its output says it was the machine: "disk" or "cache". A cache
    error beside a test run that finished (TESTS_RAN) is not the stop: the tests failed (D443). Only Stage 2 reads
    this (stage2_steps); the outcome itself stays PASS, FAIL, HUNG or SKIPPED, which Stages 5 and 6 judge by."""
    if not step_failed(outcome):
        return None
    return next(
        (kind for kind, said in STOPS if said.search(text) and not (kind == "cache" and TESTS_RAN.search(text))), None
    )


def step_outcome(ports: LandingPorts, rc: int, text: str) -> str:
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
    return "PASS" if rc == 0 or records_pass(ports, text) else "FAIL"


def step_lines(result: dict) -> list[str]:
    lines = [f"{result['outcome']} {result['name']} ({result['seconds']:.0f} s)"]
    if step_failed(result["outcome"]):
        lines.extend(f"  | {line}" for line in result["tail"])
    return lines
