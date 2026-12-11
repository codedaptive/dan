"""ccwuji_verbs: the closed tables check_ccwuji and check_ccwuji_landing judge a `ccwuji` command by.

SPEC-branch-flow-v5.5 §11 ("What an agent runs") splits ccwuji's verbs by who runs them:
- The agent verbs: the writes save, absorb and resolve, and the read status. An agent runs them in its own request or
  attempt folder; resolve and absorb take a request folder only, and absorb takes no --path, so the own-folder rule is
  its whole check. A verb that writes takes no --actor: Wuji names the request as the actor from the folder's record.
- The reads (status, log, stats, help) and the help flags change nothing, so they take any flag, --actor included,
  since on a read --actor only filters.
- Every other verb (join, need, undo, folder, squash, land, publish, ...) moves a branch, a folder or a record and is
  the landing script's, run through codeteam-land. join is one of these although Wuji SPEC-cli 01 lists it as an
  agent verb, because Stage 2 wraps it (the ZIT lock wait, and G1 again when the request moved).
Every verb in none of these tables is a harness verb, an unknown one included: the list is closed, so a verb Wuji adds
is refused until it is named here.
The landing verbs (land, publish, and publish-hotfix, a second publish that pushes) are the integrator's step (the
charter's always-true 4): check_ccwuji_landing refuses them in every codeteam session but the integrator's, the
orchestrator, designers, Kong and unwalled lanes included, unless a help flag is given.
"""

AGENT_VERBS = frozenset({"status", "save", "resolve", "absorb"})
WRITE_VERBS = frozenset({"save", "absorb", "resolve"})
READ_VERBS = frozenset({"log", "stats", "help"})
HELP_FLAGS = frozenset({"--help", "-h", "--version"})
LANDING_VERBS = frozenset({"land", "publish", "publish-hotfix"})
