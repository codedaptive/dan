# finding_kinds: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- review
# Stage 3 (the guard alone) reviews work-order commits before landing; Nagatha writes tests in feature rounds after
# landing. Perkins is not a feature owner: he reviews landed work when his orchestrator asks (D561).

FINDING_KINDS = ("spec", "architecture", "boundary", "layer", "security", "test", "comment", "convention", "other")
