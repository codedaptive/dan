from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def repo_access_missing(t: Team) -> str | None:
    """new-team.md step 2: the repo has a reachable origin and gh is installed and signed in.

    Checked in order, the first failure returned: origin is set, origin answers ls-remote, gh is found, and
    `gh auth status` succeeds. gh is CODETEAM_GH when set, else gh on PATH: bin/codeteam puts /opt/homebrew/bin
    first on PATH, so a test cannot shadow gh with a PATH stub (the same pattern as CODETEAM_CODEGRAPH).
    """
    def git(*words: str):
        return host.subprocess.run(["git", "-C", str(t.repo), *words], capture_output=True, text=True)

    got = git("remote", "get-url", "origin")
    if got.returncode != 0:
        return (f"step 2, repo: {t.repo} has no origin; gh repo create codedaptive/{t.repo_name} --private, then "
                f"git -C {t.repo} remote add origin https://github.com/codedaptive/{t.repo_name}.git")
    listed = git("ls-remote", "origin")
    if listed.returncode != 0:
        reason = next(iter(listed.stderr.strip().splitlines()), "")
        return (f"step 2, repo: origin {got.stdout.strip()} is not reachable ({reason}); "
                f"fix the remote or run gh auth login")
    gh = host.os.environ.get("CODETEAM_GH") or host.shutil.which("gh")
    if gh is None:
        return "step 2, repo: gh is not installed; brew install gh, then gh auth login"
    if host.subprocess.run([gh, "auth", "status"], capture_output=True, text=True).returncode != 0:
        return "step 2, repo: gh is not authenticated; run gh auth login"
    return None
