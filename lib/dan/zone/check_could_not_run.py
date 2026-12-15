"""CHECK_COULD_NOT_RUN: run_check's ok when the check command exited 5 (it could not run; not a code failure)."""


from dan.model.errors import FalsyMarker


# Distinct from both a failed check (False) and a missing gate (None).
CHECK_COULD_NOT_RUN = FalsyMarker()
