"""The file names and result names more than one zone-tool command reads."""
RECORD = ".test-record.json"
LEDGER = ".ledger.md"
LEDGER_CLOSED = ".ledger-closed"
REVIEW_MARK = ".comment-review"
# The results a reader counts as passing. NO TESTS (a run that ran no test) fails nothing: zit reads it as "none" and
# fails only a run that could not start (S-34). It is a result of its own because a zone folder missing its crates
# recorded PASS with no test run (wo-zone-v55-zit-runs-zits).
PASSING = ("PASS", "NO TESTS")
GUARD_FILE = "codeteam-test-guards.json"
