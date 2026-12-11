# union_logs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Three constants in one file: the union-logs patterns and the two marker lines that bound them, used together.

UNION_LOGS = ("CHANGELOG.md", "*_CHANGELOG.md")   # changelogs only: DECISIONS.md and RULINGS.md merge as plain text
UNION_MARK = "# codeteam: append-only logs merge by union"
UNION_END = "# codeteam: end of append-only logs"
