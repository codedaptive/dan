"""land: merge a squash onto integration and move integration only if the merge is clean, with jj or under history
"ccwuji" with ccwuji, for codeteam_jj.land."""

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
    """Merge the squash onto integration, union-resolve what git marks union, and move integration only if clean (SPEC v5.5 §8.1, §14.2).

    Under history "ccwuji", `ccwuji land` lands the squash, given as a commit or as the ccwuji change ID (or a unique
    prefix of one) of a squash at refs/wuji/squash/* (_ccwuji_commit), on the integration branch ccwuji is configured
    with; integration and message are not used.
    A conflict lands nothing and returns the files ccwuji names."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    if host.history() == "ccwuji":
        return _ccwuji_land(cwd, squash, config, run)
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


def _ccwuji_land(cwd, squash, config, run):
    # ccwuji land takes only a full commit ID.
    commit = host._ccwuji_commit(cwd, squash, config, run)[1]
    try:
        answer = host.codeteam_ccwuji(["land", commit], cwd, config=config, run=run)
    except host.JjError as error:
        if error.answer is None or error.answer.get("outcome") != "conflict":
            raise
        return host.Landing(False, None, tuple(error.answer["files"]), ())
    # ccwuji's answer names no paths it resolved, so resolved stays empty.
    return host.Landing(True, answer["integration"], (), ())
