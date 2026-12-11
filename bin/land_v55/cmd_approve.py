from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_approve(team, a):
    """Record the approval of a zone's squash out at the commit its reviewer read (SPEC v5.5 §7.3-7.4). a.change (a
    change ID or a commit) is resolved once, to its change ID, which only the printed lines use, and its current
    commit, whose zone (zone_at_commit) the approval is saved under. With --with-fix REQUEST, run before the fold of
    Kong's fix request REQUEST into the squash: the approval sits at the reviewed commit and records the request's
    name, tip and diff from its start commit (_approve_with_fix). Without a commit, re-record the approval at the current commit when rerecord_approval keeps
    it; exit 3 when it changed, or when the current commit was made before the approval or their order cannot be shown.
    Each save runs under the approvals lock (SPEC v5.5 §9); each approval saved tells the
    integration builder (ready_to_builder), with when it lands (landing_when, SPEC v5.5 §8)."""
    host.require_v55("approve", team)
    with host.jj_failures(f"approve {a.change}"):
        change_id, current = host.codeteam_jj.resolve_revision(team.repo, a.change)
        zone = host.zone_at_commit(team, current, f"approve {a.change}")
        previous = host.approved_commit(team, zone, current)
        if getattr(a, "with_fix", None):
            _approve_with_fix(team, a, change_id, zone, current, previous)
            return
        if a.commit is None:
            host.rerecord_approval(team, a.change, change_id, zone, current, previous)
            return
        if a.commit != current:
            host.die(f"approve {a.change}: it is at {current}, not {a.commit}; review it again")
        with host.approvals_lock(team):
            host.save_approval(team, zone, current, "review", previous)
        print(f"approved {change_id} {current}")
        host.ready_to_builder(team, zone, change_id, current, host.landing_when(team, zone, current))


def _approve_with_fix(team, a, change_id, zone, current, previous):
    """Approve the zone's squash at a.commit, its current commit, with Kong's fix request a.with_fix: its branch
    req/<zone>/<request> gives the tip, its merge-base with zone/<zone> the folder's start commit, and the fix is the
    text of fix_diff from start to tip. Record "review-fix" at a.commit with the fix part fix_record builds (reviewed
    a.commit, the fix, the request's name, the tip). Die, recording nothing, when a.commit is missing or not current,
    when the request's branch does not exist, when a.commit has no Wuji-Squash-Of trailer, when the zone commit that
    trailer names (the squash's source: ccwuji makes the squash from it, off zone/<zone>) is not the start or an
    ancestor of it, or when the fix changes nothing. Saved,
    the integration builder is told it lands once the fix request is folded (ready_to_builder)."""
    if a.commit is None:
        host.die(f"approve {a.change}: --with-fix needs the reviewed COMMIT")
    if a.commit != current:
        host.die(f"approve {a.change}: it is at {current}, not {a.commit}; review it again")
    request = a.with_fix
    branch = f"refs/heads/req/{zone}/{request}"
    tip = host.git(team.repo, "rev-parse", "--verify", "--quiet", f"{branch}^{{commit}}", check=False).stdout.strip()
    if not tip:
        host.die(f"approve {a.change}: no fix request {request} in zone {zone} ({branch} does not exist)")
    start = host.git(team.repo, "merge-base", tip, f"refs/heads/zone/{zone}", check=False).stdout.strip()
    source = _squash_source(team, a.commit)
    if not source:
        host.die(f"approve {a.change}: {a.commit} has no Wuji-Squash-Of trailer, so its fix cannot be placed")
    if not start or host.git(team.repo, "merge-base", "--is-ancestor", source, start, check=False).returncode:
        host.die(f"approve {a.change}: fix request {request} starts at {start or 'no commit of zone/' + zone}, not "
                 f"at or after {source}, the zone commit {a.commit} was made from; cut the fix folder from the zone")
    fix = host.codeteam_jj.fix_diff(team.repo, start, tip)
    if not fix.strip():
        host.die(f"approve {a.change}: fix request {request} changes nothing since {a.commit}; "
                 f"approve {a.change} {a.commit}")
    record = host.fix_record({"reviewed": a.commit, "fix": fix, "fix_request": request, "fix_tip": tip})
    with host.approvals_lock(team):
        host.save_approval(team, zone, a.commit, "review-fix", previous, fix=record)
    print(f"approved {change_id} {a.commit} with the fix request {request}; land-change holds it until "
          f"fold {zone} --fix {request}")
    host.ready_to_builder(team, zone, change_id, a.commit, f"it lands once the fix request {request} is folded in")


def _squash_source(team, commit):
    """The zone commit the squash commit was made from, its Wuji-Squash-Of trailer; "" when it has none."""
    return host.git(team.repo, "log", "-1", "--format=%(trailers:key=Wuji-Squash-Of,valueonly,separator=)",
                    commit).stdout.strip()
