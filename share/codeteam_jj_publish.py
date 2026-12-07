"""publish: move the base bookmark to integration only if it is still where expected, with jj or under history "ccwuji"
with ccwuji, for codeteam_jj.publish."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def publish(cwd, base, integration, expected, *, config, run=None) -> str:
    """Move the base bookmark to integration only if it is still at expected; with jj push nothing (SPEC v5.5 §8.4,
    settled S-1, S-5).

    Under history "ccwuji" the base branch is read with git and `ccwuji publish` pushes integration to origin and the
    base ends on it locally (SPEC v5.5 §8 step 4 names a develop base with a Backporter; moot fact a0747280,
    "codeteam-jj mr publish push per team"): plain publish is for a develop base with a Backporter, such as mortar's;
    a team whose published branch is itself the gated one would use `ccwuji publish --no-push`, once a later order
    builds it. PublishRefused before any write when the base is not at expected, and after it when the base did not
    end on integration."""
    if not base:
        raise ValueError("a base revision is required")
    if not integration:
        raise ValueError("an integration revision is required")
    if not expected:
        raise ValueError("an expected base commit is required")
    if host.history() == "ccwuji":
        return _ccwuji_publish(cwd, base, integration, expected, config, run)
    host.require_version(cwd, config=config, run=run)
    target = host._log(cwd, integration, host._LIST_COMMITS, config, run).strip()
    position = host._log(cwd, base, host._LIST_COMMITS, config, run).strip()
    if position != expected:
        raise host.PublishRefused(base, expected, position)
    # --from makes the move conditional in the same jj operation; when the base has moved jj prints
    # "No bookmarks to update." and exits 0 (jj-land-publish-hand1.log:219-231), so the position is read back.
    host._jj(["bookmark", "move", base, "--from", expected, "--to", target], cwd, config, run)
    position = host._log(cwd, base, host._LIST_COMMITS, config, run).strip()
    if position != target:
        raise host.PublishRefused(base, expected, position)
    return target


def _ccwuji_publish(cwd, base, integration, expected, config, run):
    position = _commit(cwd, base, config, run)
    if position != expected:
        raise host.PublishRefused(base, expected, position)
    host.codeteam_ccwuji(["publish"], cwd, config=config, run=run)
    target = _commit(cwd, integration, config, run)
    position = _commit(cwd, base, config, run)
    if position != target:
        raise host.PublishRefused(base, expected, position)
    return target


def _commit(cwd, revision, config, run):
    return host._git(["rev-parse", revision], cwd, config, run).stdout.strip()
