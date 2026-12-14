from __future__ import annotations

host: object


def own_commit_files(team: Team, top: Path, base: str, paths: list[str] | None) -> list[str]:
    """Return the git pathspecs shared by the request's diff fingerprint and tool-check coverage."""
    files = ["."]
    if paths and (merges := host.git_stdout(top, "rev-list", "--merges", "--parents", f"{base}..HEAD")):
        sides = [side for line in merges.splitlines() for side in line.split()[2:]]
        own = host.git_stdout(top, "log", "-z", "--no-merges", "--name-only", "--format=", "HEAD", "--not", base,
                              *sides)
        files = sorted({*paths, *(f":(literal){name}" for name in own.split("\0") if name)})
    if host.runs_ccjin(team):
        files.append(":(exclude)validation/jin")
    return files
