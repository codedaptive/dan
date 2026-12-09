from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def widen_zone_folder(team: Team, zone: str, folder: Path, cfg: Path, *, held: bool = False,
                      paths: list[str] | None = None, raise_errors: bool = False, wait: bool = False) -> None:
    """Widen the zone's folder to its zone folder paths at zone/<zone>'s commit, best effort: a widen only adds paths
    the folder worked without until now, so a JjError prints `zone folder <zone> not widened: <e>`, a die in
    zone_folder_paths (the zone's paths match nothing; die already printed why) prints `zone folder <zone> not
    widened`, and the caller goes on; the next use or zit retries.
    raise_errors=True: a JjError propagates instead of printing, after the ZIT lock is released, so ensure_zone_folder's
    wait can tell ccwuji's busy folders lock from other errors (ccwuji_folder_retry) and print the line itself.
    held=False: the zone's ZIT lock is only tried, never waited on, so there is no lock-order deadlock with zit, which
    holds the ZIT lock and never the folder lock, and a running ZIT never sees files appear mid-run. When zit, a join
    or a squash holds it the widen is skipped silently; zit widens when it starts. A JjError taking the lock is best
    effort too (raised under raise_errors). held=True: the caller already holds the ZIT lock, whose flock is not
    re-entrant (a second flock on the same file blocks), so none is taken.
    paths: the zone folder paths the caller already walked (ensure_zone_folder, outside both locks); the folder is
    widened to them as given and zone_folder_paths is not called, so the ZIT lock covers only the widen. None: they are
    walked here, under the ZIT lock.
    wait=True: while ccwuji refuses the widen because its folders lock is held, retry with no deadline
    (ccwuji_folder_retry); each try takes the ZIT lock as held says and releases it before the wait. Any other JjError
    is best effort as above."""
    if wait:
        try:
            host.ccwuji_folder_retry(lambda: host.widen_zone_folder(team, zone, folder, cfg, held=held, paths=paths,
                                                                    raise_errors=True), f"zone folder {zone}")
        except host.codeteam_jj.JjError as e:
            if raise_errors:
                raise
            print(f"zone folder {zone} not widened: {e}", file=host.sys.stderr)
        return
    with host.ExitStack() as stack:
        try:
            if not held:
                stack.enter_context(host.codeteam_jj.zit_lock(team.repo, f"zone/{zone}", lock=host.try_exclusive))
            host.codeteam_jj.widen_folder(folder, host.zone_folder_paths(team, zone) if paths is None else paths,
                                          config=cfg)
        except BlockingIOError:
            return
        except host.codeteam_jj.JjError as e:
            if raise_errors:
                raise
            print(f"zone folder {zone} not widened: {e}", file=host.sys.stderr)
        except SystemExit:
            print(f"zone folder {zone} not widened", file=host.sys.stderr)
