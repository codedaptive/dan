"""reset_integration: integration back on origin after a failed landing with ccwuji, for
codeteam_jj.reset_integration."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def reset_integration(cwd, integration, origin, *, config=None, run=None) -> str:
    """Put integration back on origin after a failed landing (SPEC v5.5 §8.3) and return its commit.

    `ccwuji back-out` puts the integration branch ccwuji is configured with back on ccwuji's origin; integration is
    not used. JjError when that commit is not origin's: ccwuji backs out to origin, never to a position in the middle
    of a batch."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not origin:
        raise ValueError("an origin revision is required")
    position = host.codeteam_ccwuji(["back-out"], cwd, config=config, run=run)["integration"]
    expected = host._git(["rev-parse", origin], cwd, config, run).stdout.strip()
    if position != expected:
        raise host.JjError(f"ccwuji back-out left integration at {position}, not at {origin} ({expected})")
    return position
