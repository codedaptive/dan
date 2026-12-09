"""publish: move the base branch to integration with ccwuji only if it is still where expected, for
codeteam_jj.publish."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def publish(cwd, base, integration, expected, *, config, run=None) -> str:
    """Move the base branch to integration only if it is still at expected (SPEC v5.5 §8.4, settled S-1, S-5), and
    return integration's commit.

    The base branch is read with git. cwd's git config codeteam.publishPush decides the push: exactly "false" runs
    `ccwuji publish --no-push`, which moves the local base only (moot: its remote base branch is the Backporter's to
    push); "true", any other value or unset runs `ccwuji publish`, which pushes integration to origin and the base ends
    on it locally. PublishRefused before any write when the base is not at expected, and after it when the base did not
    end on integration."""
    if not base:
        raise ValueError("a base revision is required")
    if not integration:
        raise ValueError("an integration revision is required")
    if not expected:
        raise ValueError("an expected base commit is required")
    position = _commit(cwd, base, config, run)
    if position != expected:
        raise host.PublishRefused(base, expected, position)
    host.codeteam_ccwuji(["publish", *(["--no-push"] if _push_off(cwd, config, run) else [])], cwd, config=config,
                         run=run)
    target = _commit(cwd, integration, config, run)
    position = _commit(cwd, base, config, run)
    if position != target:
        raise host.PublishRefused(base, expected, position)
    return target


def _commit(cwd, revision, config, run):
    return host._git(["rev-parse", revision], cwd, config, run).stdout.strip()


def _push_off(cwd, config, run):
    # git config --get exits 1 for an unset key, which _git raises as JjError: unset reads as push.
    try:
        return host._git(["config", "--get", "codeteam.publishPush"], cwd, config, run).stdout.strip() == "false"
    except host.JjError:
        return False
