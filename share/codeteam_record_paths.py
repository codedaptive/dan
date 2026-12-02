"""record_paths: the test-record files a landing step's zone-test runs wrote, from its output (codeteam-jj #4664
item 3, D554).

zone-test ends each run with one summary line naming its record, `zone-test: <VERDICT> (exit N); record <path>`; a
run killed by a signal has `(exit -N, killed by SIG<NAME>)` (or `killed by signal N`) in the parentheses, and one whose
exit was never collected `(exit unknown, <why>)`, where <why> may hold parentheses of its own. A job answered from an
existing record ends `; answered from record <path>` instead, which SUMMARY does not match; a cancelled job ends on
`BROKEN: cancelled`, with no summary line.
Stage 2 keeps the record files at landing (codeteam_keep_stage2_records), since the step's tree is removed then and the
next run in a shared tree writes over them.
"""
import re

SUMMARY = re.compile(r"^zone-test: (?:PASS|FAIL|HUNG|BROKEN) \(exit .*?\); record (\S+)\s*$", re.M)


def record_paths(text: str) -> list[str]:
    """The record paths on text's zone-test summary lines, in order, each once."""
    return list(dict.fromkeys(SUMMARY.findall(text)))
