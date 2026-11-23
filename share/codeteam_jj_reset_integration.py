"""reset_integration: integration and its folder back on origin after a failed landing, with jj or under history
"mr" with mr, for codeteam_jj.reset_integration."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def reset_integration(cwd, integration, origin, *, config, run=None) -> str:
    """Put integration and its folder back on origin after a failed landing and abandon that landing's merge (SPEC v5.5 §8.3).

    Under history "mr", `mr back-out` puts the integration branch mr is configured with back on mr's origin;
    integration is not used. JjError when that commit is not origin's: mr backs out to origin, never to a
    position in the middle of a batch."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not origin:
        raise ValueError("an origin revision is required")
    if host.history() == "mr":
        return _mr_back_out(cwd, origin, config, run)
    host.require_version(cwd, config=config, run=run)
    stale = host._log(cwd, f"{integration} & merges() ~ ::{origin}", 'change_id ++ "\\n"', config, run).strip()
    # jj refuses a backwards move without the flag (jj-land-publish-hand1.log:272-278).
    host._jj(["bookmark", "set", integration, "-r", origin, "--allow-backwards"], cwd, config, run)
    host._jj(["new", integration], cwd, config, run)
    if stale:
        # Left alone, the failed merge stays a head that a later §9.3 rebase carries and jj reports conflicted
        # (jj-land-publish-hand1.log:397-398, :411). Its parent, the squash, is not touched.
        host._jj(["abandon", stale], cwd, config, run)
    return host._log(cwd, integration, host._LIST_COMMITS, config, run).strip()


def _mr_back_out(cwd, origin, config, run):
    position = host.codeteam_mr(["back-out"], cwd, config=config, run=run)["integration"]
    expected = host._git(["rev-parse", origin], cwd, config, run).stdout.strip()
    if position != expected:
        raise host.JjError(f"mr back-out left integration at {position}, not at {origin} ({expected})")
    return position
