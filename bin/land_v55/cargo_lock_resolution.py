from __future__ import annotations

host: object


def cargo_lock_resolution(team: Team, onto: str, squash: str, paths: tuple[str, ...]) -> str | None:
    merged = host.git(team.repo, "merge-tree", "--write-tree", "--name-only", "-z", onto, squash, check=False)
    tree, *conflicts = merged.stdout.partition("\0\0")[0].split("\0")
    if merged.returncode != 1 or set(conflicts) != set(paths):
        return None

    with host.tempfile.TemporaryDirectory() as directory:
        root = host.Path(directory) / "merged"
        env = dict(host.os.environ, GIT_INDEX_FILE=str(root.parent / "index"),
                   GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
                   GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
        host.git(team.repo, "read-tree", tree, env=env)
        host.git(team.repo, "checkout-index", "-a", f"--prefix={root}/", env=env)
        for path in paths:
            lock = root / path
            lock.unlink(missing_ok=True)
            base = host.git(team.repo, "show", f"{onto}:{path}", check=False)
            if not base.returncode:
                lock.write_text(base.stdout, encoding="utf-8")
        for path in paths:
            if not _regenerate(root / path):
                return None
        for path in paths:
            blob = host.out(team.repo, "hash-object", "-w", str(root / path))
            host.git(team.repo, "update-index", "--cacheinfo", f"100644,{blob},{path}", env=env)
        resolved = host.git(team.repo, "write-tree", env=env).stdout.strip()
        return host.git(team.repo, "commit-tree", resolved, "-p", onto, "-p", squash, "-m",
                        f"Regenerate {', '.join(paths)}", env=env).stdout.strip()


def _regenerate(lock: Path) -> bool:
    try:
        commands = [("metadata", "--format-version", "1", "--offline")]
        commands += [(*command, *flags) for flags in [("--offline",), ()]
                     for command in [("update", "-w"), ("generate-lockfile",)]]
        for command in commands:
            if host.subprocess.run(["cargo", *command], cwd=lock.parent, capture_output=True).returncode == 0:
                return lock.is_file()
    except FileNotFoundError:
        return False
    return False
