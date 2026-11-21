from __future__ import annotations

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_json: object


def _tests_block(worktree: str, files: list[str], run: _Runner) -> list[str]:
    found = _json(["codegraph", "affected", "-p", worktree, "-j", *files], run)
    return ["== tests", *([f"  test {p}" for p in found.get("affectedTests", [])]
                          or ["  (no tests found by codegraph affected)"])]
