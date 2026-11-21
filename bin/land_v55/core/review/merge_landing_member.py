# merge_landing_member: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def merge_landing_member(team: Team, base: str, old: str, rec: dict, tip: str) -> tuple[str | None, list[str]]:
    merged = git(team.repo, "merge-tree", "--write-tree", "--name-only", old, tip, check=False)
    if merged.returncode == 1:
        # merge-tree separates the tree and conflict paths from its explanatory messages with a blank line.
        return None, merged.stdout.split("\n\n", 1)[0].splitlines()[1:]
    if merged.returncode:
        die(f"merge-tree failed: {merged.stdout}{merged.stderr}", 1)
    env = dict(os.environ, GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
               GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
    commit = git(team.repo, "commit-tree", merged.stdout.splitlines()[0], "-p", old, "-p", tip, "-m",
                 landing_message(rec["wo"], rec["zone"], out(team.repo, "log", "--format=%s",
                                 f"{base}..{tip}")), env=env).stdout.strip()
    return commit, []
