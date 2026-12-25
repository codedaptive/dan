AGENT_VERBS = frozenset({"status", "save", "resolve", "absorb"})
WRITE_VERBS = frozenset({"save", "absorb", "resolve"})
READ_VERBS = frozenset({"log", "stats", "help"})
STAFF_READ_VERBS = READ_VERBS | {"overlap", "disk"}
STAFF_READ_PAIRS = frozenset({("guard", "status"), ("evidence", "list")})
HELP_FLAGS = frozenset({"--help", "-h", "--version"})
LANDING_VERBS = frozenset({"land", "publish", "publish-hotfix"})
