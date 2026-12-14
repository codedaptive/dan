"""publish: move the base branch to integration with ccwuji only if it is still where expected, for
codeteam_jj.publish."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def publish(cwd, base, integration, expected, *, run=None) -> str:
    """Move the base branch to integration only if it is still at expected (SPEC v5.5 §8.4, settled S-1, S-5), and
    return integration's commit.

    The base branch is read with git. cwd's git config codeteam.publishPush decides the push: exactly "false" runs
    `ccwuji publish --no-push`, which moves the local base only, and the remote base is pushed outside this call;
    otherwise `ccwuji publish` runs, which pushes integration to origin and the base ends on it locally.
    PublishRefused before any write when the base is not at expected; when ccwuji refuses because origin's base
    moved (outcome "origin-moved"), with the base where ccwuji left it; and after the publish when the base did not
    end on integration. Any other ccwuji refusal raises its JjError unchanged."""
    if not base:
        raise ValueError("a base revision is required")
    if not integration:
        raise ValueError("an integration revision is required")
    if not expected:
        raise ValueError("an expected base commit is required")
    position = _commit(cwd, base, run=run)
    if position != expected:
        raise host.PublishRefused(base, expected, position)
    try:
        host.codeteam_ccwuji(["publish", *(["--no-push"] if _push_off(cwd, run=run) else [])], cwd,
                             run=run)
    except host.JjError as error:
        if not (isinstance(error.answer, dict) and error.answer.get("outcome") == "origin-moved"):
            raise
        raise host.PublishRefused(base, expected, _commit(cwd, base, run=run)) from error
    target = _commit(cwd, integration, run=run)
    position = _commit(cwd, base, run=run)
    if position != target:
        raise host.PublishRefused(base, expected, position)
    return target


def _commit(cwd, revision, run=None):
    return host._git(["rev-parse", revision], cwd, run=run).stdout.strip()


def _push_off(cwd, run=None):
    # git config --get exits 1 for an unset key, which _git raises as JjError: unset reads as push.
    try:
        return host._git(["config", "--get", "codeteam.publishPush"], cwd, run=run).stdout.strip() == "false"
    except host.JjError:
        return False
