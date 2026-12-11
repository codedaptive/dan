"""commit_of: the full commit ID a revision names, or "" when it names no single commit."""

import subprocess

import codeteam_jj


def commit_of(repo, revision, *, run=None) -> str:
    """Return the full commit ID revision names in repo, read by one `git rev-parse --verify -q <revision>^{commit}`;
    "" when git names no single commit (unknown or ambiguous, or repo is not a repository). A bare "@" is "" without
    running git: git reads it as HEAD, not the working copy. run, when given, stands in for subprocess.run."""
    if revision == "@":
        return ""
    found = (run or subprocess.run)([codeteam_jj.GIT, "rev-parse", "--verify", "-q", f"{revision}^{{commit}}"],
                                    cwd=str(repo), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return found.stdout.strip() if found.returncode == 0 else ""
