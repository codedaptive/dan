"""setup_repo: make a folder a colocated jj repository tracking the base, for codeteam_jj.setup_repo."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def setup_repo(repo, *, config, base, remote="origin", run=None) -> bool:
    """Make repo a jj repository tracking base; return True if it ran the init."""
    repo = host.Path(repo)
    host.require_version(repo, config=config, run=run)
    initialized = not (repo / ".jj").is_dir()
    if initialized:
        # Colocated so the existing git repository and its tools keep working on the same commits.
        host._jj(["git", "init", "--colocate"], repo, config, run)
    # Without tracking, `jj git push` refuses the bookmark (trial finding 6).
    host._jj(["bookmark", "track", f"{base}@{remote}"], repo, config, run)
    return initialized
