from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_unsaved_diff(team: Team, rec: dict) -> Path:
    """Write a request folder's unsaved work inside its sparse paths to <land dir>/discarded/<wo>-<UTC time>.diff and
    return that path: its tracked changes against HEAD, staged and unstaged, then a new-file patch for each untracked
    file git does not ignore. Patches are binary (--binary), so the diff is read and written as bytes; `git apply`
    restores its content, as unstaged changes, in a folder at the same HEAD. Written to a .tmp file and moved into
    place, so the diff is whole or absent."""
    tree = host.Path(rec["tree"])
    paths = rec.get("paths") or ["."]
    patch = _git(tree, "diff", "--binary", "HEAD", "--", *paths)
    untracked = _git(tree, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths)
    for name in filter(None, untracked.split(b"\0")):
        # --no-index exits 1 when the files differ, which a new file always does against /dev/null.
        patch += _git(tree, "diff", "--binary", "--no-index", "--", "/dev/null", host.os.fsdecode(name), ok=(0, 1))
    stamp = host.dt.datetime.now(host.dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = team.dir / "discarded" / f"{rec['wo']}-{stamp}.diff"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_bytes(patch)
    host.os.replace(tmp, path)
    return path


def _git(tree, *args: str, ok: tuple[int, ...] = (0,)) -> bytes:
    """git's stdout as bytes, run in tree; raises CalledProcessError on an exit code not in ok."""
    run = host.subprocess.run(["git", "-C", str(tree), *args], capture_output=True)
    if run.returncode not in ok:
        raise host.subprocess.CalledProcessError(run.returncode, run.args, run.stdout, run.stderr)
    return run.stdout
