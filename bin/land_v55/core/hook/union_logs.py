# union_logs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Three constants in one file: the union-logs patterns and the two marker lines that bound them, used together.

UNION_LOGS = ("DECISIONS.md", "CHANGELOG.md", "*_CHANGELOG.md")   # not RULINGS.md (R-21: a duplicate ruling number must clash)
UNION_MARK = "# codeteam: append-only logs merge by union"
UNION_END = "# codeteam: end of append-only logs"
