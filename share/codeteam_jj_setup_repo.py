"""setup_repo: make a folder a colocated jj repository tracking the base, or under history "mr" have mr init it, for
codeteam_jj.setup_repo."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def setup_repo(repo, *, config, base, remote="origin", run=None, integration=None, zones=None) -> bool:
    """Make repo a jj repository tracking base, or under history "mr" write its mr config; return True if it ran the
    init. integration (a branch name) and zones (each zone's list of paths) are mr's, and mr needs both."""
    repo = host.Path(repo)
    if host.history() == "mr":
        return _mr_init(repo, config, base, remote, run, integration, zones)
    host.require_version(repo, config=config, run=run)
    initialized = not (repo / ".jj").is_dir()
    if initialized:
        # Colocated so the existing git repository and its tools keep working on the same commits.
        host._jj(["git", "init", "--colocate"], repo, config, run)
    # Without tracking, `jj git push` refuses the bookmark (trial finding 6).
    host._jj(["bookmark", "track", f"{base}@{remote}"], repo, config, run)
    return initialized


def _mr_init(repo, config, base, remote, run, integration, zones):
    missing = [name for name, value in (("integration", integration), ("zones", zones)) if not value]
    if missing:
        raise host.JjError(f"mr init at {repo} needs {' and '.join(missing)}")
    host.mr_require_version(repo, config=config, run=run)
    zone_args = [arg for zone, paths in zones.items() for arg in ("--zone", f"{zone}={','.join(paths)}")]
    answer = host.codeteam_mr(["init", "--origin", base, "--integration", integration, "--remote", remote, *zone_args],
                              repo, config=config, run=run)
    # mr answers "written" when it wrote the config and "already-done" when the same config was there.
    return answer["outcome"] == "written"
