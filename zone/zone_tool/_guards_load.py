"""The name of the test guards' state file in a worktree's git dir."""

# _guards_save writes it (for record_review and guards_write_back); every caller loads it with _guards_load_strict.
GUARD_FILE = "codeteam-test-guards.json"
