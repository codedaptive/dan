"""The name of the test guards' state file in a worktree's git dir."""

# Every reader loads it with _guards_load_strict; _guards_save writes it and guards_lock names the lock beside it.
GUARD_FILE = "codeteam-test-guards.json"
