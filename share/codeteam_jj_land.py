"""land: merge a squash onto integration and move integration only if the merge is clean, with jj or under history
"mr" with mr, for codeteam_jj.land."""

import re

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# mr land takes only a full commit ID, SHA-1 or SHA-256, in lowercase hex.
_FULL_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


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

    Under history "mr", `mr land` lands the squash, given as its full commit ID or as the mr change ID of a squash
    at refs/mortar/squash/*, on the integration branch mr is configured with; integration and message are not used.
    A conflict lands nothing and returns the files mr names."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    if host.history() == "mr":
        return _mr_land(cwd, squash, config, run)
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


def _squash_commit(cwd, squash, config, run):
    # The squash's commit: squash itself when it is a full commit ID, else the squash whose message carries it as
    # the Mortar-Change-Id trailer mr writes.
    if _FULL_COMMIT.fullmatch(squash):
        return squash
    refs = host._git(["for-each-ref", "--format=%(objectname) %(trailers:key=Mortar-Change-Id,valueonly,separator=)",
                      "refs/mortar/squash/"], cwd, config, run).stdout
    for line in refs.splitlines():
        commit, _, change = line.partition(" ")
        if change.strip() == squash:
            return commit
    raise host.JjError(f"no squash at refs/mortar/squash/ carries change {squash}")


def _mr_land(cwd, squash, config, run):
    commit = _squash_commit(cwd, squash, config, run)
    try:
        answer = host.codeteam_mr(["land", commit], cwd, config=config, run=run)
    except host.JjError as error:
        if error.answer is None or error.answer.get("outcome") != "conflict":
            raise
        return host.Landing(False, None, tuple(error.answer["files"]), ())
    # mr's answer names no paths it resolved, so resolved stays empty.
    return host.Landing(True, answer["integration"], (), ())
