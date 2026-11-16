from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_land_change(team, a):
    """G6: land the approved change on integration, which is first put on base when its recorded position is behind
    base's (integration_onto_base). Exit 0 landed (its change list printed), 2 conflicted (the squash
    goes back to its zone), 3 changed since its approval or its zone's ZIT lock is held, 5 refused.

    A landing waits in LANDING_FILE for land-verdict (G7), with the integration test commands G7 runs printed and kept
    in its record under "g7" (g7_commands), except a comment-only squash (comment_only_squash, §8 step 5): its
    record says so and it is published at once without G7, with land-verdict pass's exit codes: 3 the
    publish refused, 1 a publish failure, which leaves the record waiting for `land-verdict <change> pass`.

    The first resolve gives only the full change ID, to find the zone whose squash out it is. That zone's ZIT lock is
    then held, taken without waiting, from a second look at the squash and a second resolve of its commit ID through
    the approval check and the land, so no join, squash, rework or withdraw changes the squash between the commit approved and
    the commit landed and recorded. A held lock refuses rather than waits: waiting would hold the queue's lock for as
    long as the zone's tests run."""
    host.require_v55("land-change", team)
    with host.Lock(team):
        cfg = host.jj_config(team)
        # S-1 before any jj call: a ref moved by anything else stops every landing.
        if host.positions_hold(team):
            host.die(f"land-change {a.change}: the v55 guard holds landings: integration or base is off its recorded "
                "position")
        waiting = team.dir / host.LANDING_FILE
        if waiting.is_file():
            change_id = host.json.loads(waiting.read_text())["change_id"]
            host.die(f"land-change {a.change}: {change_id} is landed and waits for its verdict: land-verdict {change_id} "
                "pass|fail")
        with host.jj_failures(f"land-change {a.change}"):
            change_id = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)[0]
            # Only zones with a folder are asked: squash_out runs jj in the zone's folder.
            zone = next((z for z in host.v55_zones(team)
                         if (team.root / "zwt" / z).is_dir() and host.zone_squash(team, z, cfg) == change_id), None)
            if zone is None:
                host.die(f"land-change {a.change}: no zone's squash record holds {change_id}")
            folder, current, landing = host.land_under_zit_lock(team, a.change, change_id, zone, cfg)
        if not landing.landed:
            host.refuse_conflicted_landing(team, change_id, zone, landing)
        host.record_positions(team, {f"refs/heads/{team.integration}": landing.position}, "land-change")
        print(f"landed {change_id} on {team.integration} at {landing.position}")
        if landing.resolved:
            print(f"union-resolved: {', '.join(landing.resolved)}")
        base = host.recorded_positions(team.dir / host.POSITIONS_FILE)[f"refs/heads/{team.m.get('base', 'main')}"]
        # §8 step 2 (the change list) runs for every landing, comment-only or not.
        rec = {"change_id": change_id, "commit": current, "zone": zone, "position": landing.position, "base": base,
               "changed": host.landing_list(team, folder, base, landing.position), "time": host.now()}
        if host.comment_only_squash(team, current):
            rec["no_build"] = host.no_build_label("comment-only")
            host.save_record(waiting, rec)
            print(rec["no_build"])
            with host.jj_failures(f"land-change {a.change}"):
                host.publish_landing(team, a.change, rec, folder, cfg, "land-change")
        else:
            rec["g7"] = host.g7_commands(team, folder, base, rec["changed"])
            host.save_record(waiting, rec)
