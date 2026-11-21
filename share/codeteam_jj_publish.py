"""publish: move the base bookmark to integration only if it is still where expected, for codeteam_jj.publish."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def publish(cwd, base, integration, expected, *, config, run=None) -> str:
    """Move the base bookmark to integration only if it is still at expected; push nothing (SPEC v5.5 §8.4, settled S-1, S-5)."""
    if not base:
        raise ValueError("a base revision is required")
    if not integration:
        raise ValueError("an integration revision is required")
    if not expected:
        raise ValueError("an expected base commit is required")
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
