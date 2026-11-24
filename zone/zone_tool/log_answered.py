"""Whether a job log says `zone-test` answered from an existing record instead of running."""
import re

from zone_tool.wait_for_lock import SINGLE_WAIT

# The line answer_from_record prints when it answers from a record. The runner holds the same rule
# (buildq's constants.ANSWERED); the two must match, or a fallback and the runner settle the same log differently.
ANSWERED = re.compile(r"zone-test: (PASS|FAIL|TIMEOUT) at \d\d:\d\d already recorded")
# Read at most this many characters of a line, as the runner does, so one huge line costs at most that much reading.
LINE_CHARS = 512


def log_answered(log_path) -> bool:
    """True when the log's first line after any leading --single wait lines is the answered line; nothing later
    counts. A log that cannot be read is not answered."""
    try:
        with open(log_path, errors="replace") as log:
            line = log.readline(LINE_CHARS)
            while line.rstrip("\n") == SINGLE_WAIT:
                line = log.readline(LINE_CHARS)
    except OSError:
        return False
    return ANSWERED.match(line) is not None
