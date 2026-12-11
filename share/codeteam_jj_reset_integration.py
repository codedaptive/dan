"""reset_integration: integration back on origin after a failed landing with ccwuji, for
codeteam_jj.reset_integration."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def reset_integration(cwd, integration, origin, *, run=None) -> str:
    """Put integration back on origin after a failed landing (SPEC v5.5 §8.3) and return its commit.

    origin is resolved first, so an origin that does not resolve raises JjError before anything is backed out. Then
    `ccwuji back-out` puts the integration branch ccwuji is configured with back on ccwuji's origin. When back-out
    fails, the JjError says where refs/heads/<integration> is now (or that it could not be read), with ccwuji's
    answer kept. JjError when the commit back-out reports is not origin's: ccwuji backs out to origin, never to a
    position in the middle of a batch."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not origin:
        raise ValueError("an origin revision is required")
    try:
        expected = host._git(["rev-parse", origin], cwd, run=run).stdout.strip()
    except host.JjError as error:
        raise host.JjError(f"origin {origin} does not resolve, so nothing was backed out: {error}") from error
    try:
        position = host.codeteam_ccwuji(["back-out"], cwd, run=run)["integration"]
    except host.JjError as error:
        try:
            commit = host._git(["rev-parse", "--verify", f"refs/heads/{integration}"], cwd, run=run).stdout.strip()
            failure = host.JjError(f"{error}; integration is at {commit}")
        except host.JjError as read_error:
            failure = host.JjError(f"{error}; integration's position could not be read: {read_error}")
        failure.answer = error.answer
        raise failure from error
    if position != expected:
        raise host.JjError(f"ccwuji back-out left integration at {position}, not at {origin} ({expected})")
    return position
