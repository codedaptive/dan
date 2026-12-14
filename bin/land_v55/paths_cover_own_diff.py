from __future__ import annotations

host: object


def paths_cover_own_diff(team: Team, top: Path, base: str, paths: list[str], rec_paths: list[str] | None) -> bool:
    """Whether the checked paths cover every non-deleted file in the request's own diff."""
    root = top.resolve()
    checked = [host.os.path.relpath(host.Path(p).resolve(), root) for p in paths]
    names = host.git_stdout(top, "diff", "--name-only", "-z", "--no-renames", "--diff-filter=d", base, "HEAD", "--",
                            *host.own_commit_files(team, top, base, rec_paths))
    return all(any(file.is_relative_to(path) for path in checked)
               for file in map(host.Path, filter(None, names.split("\0"))))
