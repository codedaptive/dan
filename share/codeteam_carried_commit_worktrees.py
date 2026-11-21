"""Which work order tree made each of a tree's unlanded commits, as its Worktree trailer says (Orc #6811, D559)."""
import subprocess

# One record per commit: its sha, a NUL, then the Worktree trailer values NUL-separated, ended by a record separator,
# so a commit with several Worktree lines stays one record.
_FORMAT = "%H%x00%(trailers:key=Worktree,valueonly,separator=%x00)%x1e"


def commit_worktrees(tree: str | None, landing: str) -> dict[str, str]:
    """{full sha: Worktree trailer value} for the non-merge commits of the tree's HEAD not on landing that carry the
    trailer, the first value when there are several; none when no tree is named or git cannot read it."""
    if not tree:
        return {}
    found = subprocess.run(["git", "-C", tree, "log", "--no-merges", f"--format={_FORMAT}", "HEAD", f"^{landing}",
                            "--"], capture_output=True, text=True)
    if found.returncode != 0:
        return {}
    pairs = (record.strip("\n").split("\x00") for record in found.stdout.split("\x1e"))
    return {fields[0]: fields[1].strip() for fields in pairs if len(fields) > 1 and fields[1].strip()}
