"""squash_out: the change ID of a zone's squash out, or None, for codeteam_jj.squash_out."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def squash_out(repo, zone_folder, origin, zone, *, config, run=None) -> str | None:
    """Return the change ID of the zone's squash out, or None; zone is the zone bookmark name ("zone/<zone>" from codeteam-land).

    With jj, the same rule squash refuses on (settled S-2): a squash on origin, behind it or divergent is out; one gone or in
    origin is not. Under history "ccwuji", the squash out is refs/wuji/squash/<zone> in repo, which ccwuji keeps until
    the squash is published or withdrawn, and its change ID is that commit's Wuji-Change-Id trailer; zone_folder and
    origin are not used. Never raises Divergent. Takes no lock: a caller acting on the answer holds
    zit_lock(repo, zone) around both, since the flock is not re-entrant.
    """
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if host.history() == "ccwuji":
        # ccwuji names a zone without the "zone/" its branch carries; a missing ref lists nothing.
        ref = f"refs/wuji/squash/{zone.removeprefix('zone/')}"
        listed = host._git(["for-each-ref", "--format=%(trailers:key=Wuji-Change-Id,valueonly,separator=)", ref],
                           repo, config, run)
        return listed.stdout.strip() or None
    host._jj_dir(repo)
    host.require_version(zone_folder, config=config, run=run)
    return host._squash_out(host._zone_file(repo, host.SQUASH_PREFIX, zone), zone_folder, origin, config, run) or None
