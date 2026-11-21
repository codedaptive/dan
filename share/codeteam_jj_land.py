"""land: merge a squash onto integration and move integration only if the merge is clean, for codeteam_jj.land."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _settle_merge(repo, cwd, merge, config, run):
    # Returns (resolved, left) for the landing merge.
    if host._state(cwd, merge, config, run) == "clean":
        return (), ()
    resolved, left = host._union_step(repo, cwd, merge, config, run)
    if not resolved:
        return (), left
    if host._state(cwd, merge, config, run) == "clean":
        return resolved, ()
    return resolved, tuple(path for path, _ in host._conflict_lines(cwd, merge, config, run))


def land(repo, cwd, integration, squash, message, *, config, run=None) -> host.Landing:
    """Merge the squash onto integration, union-resolve what git marks union, and move integration only if clean (SPEC v5.5 §8.1, §14.2)."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    host.require_version(cwd, config=config, run=run)
    merge = host._created(host._jj(["new", integration, squash, "--no-edit", "-m", message], cwd, config, run))
    try:
        resolved, left = _settle_merge(repo, cwd, merge, config, run)
        if not left:
            host._jj(["bookmark", "move", integration, "--to", merge], cwd, config, run)
    except host.JjError:
        # Until integration points at it the merge is a stray head; abandoned, as would_merge does.
        host._jj(["abandon", merge], cwd, config, run)
        raise
    if left:
        host._jj(["abandon", merge], cwd, config, run)
        return host.Landing(False, None, left, resolved)
    # The integration folder onto the landed merge (§8.1; jj-land-publish-hand1b.log:17-22).
    host._jj(["new", integration], cwd, config, run)
    return host.Landing(True, host._log(cwd, integration, host._LIST_COMMITS, config, run).strip(), (), resolved)
