from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_squash(team, a):
    """Squash the zone's work since base into one change on base (SPEC v5.5 §7.1), or, while its last squash is still
    out, remake that squash from the zone's tip (settled S-2); a non-empty -m then also replaces that squash's
    description. Exit 2 when ccwuji refuses the squash or rework for a conflict, naming the conflicted files (no
    conflicted squash is made), or because the zone stays paused (exit_on_paused: after-publish left its replay onto
    origin conflicted, and a pause on receipt files only was not settled), naming its folder (and files, as status
    reads them); exit 1 for any other ccwuji refusal.
    A zone a landing set holds squashes its own changes as any zone does (SPEC v5.5 §17 step 5). The message a first
    squash writes carries the Doc-Level lines of
    the commits it replaces (origin..zone/<zone>, read once under the lock), one per document at its highest level
    (with_doc_levels), so the docs pass still sees them; a line naming a
    document the squash's net change from origin leaves untouched (squash_paths, read under the lock only when a
    member line or -m names a document) is left out. A rework with -m carries them the same way; without -m it passes
    no message and adds no member level (ccwuji remakes the squash from its caller text, or writes its own subject
    when that text is empty). Each --fixes ID must be an
    open finding, or for a slow#N ID an open slow-tests follow-up, checked before the ZIT lock is taken (exit 1); the
    squash or rework records them under its change ID (record_fixes), after the IDs its zone holds from a withdrawn
    squash, and its publish closes them. A squash or rework that returns widens the zone folder to its zone's paths at
    zone/<zone>'s tip once the ZIT lock is released (widen_zone_folder, wait=True): each try only tries the ZIT lock
    and releases it before waiting out a held ccwuji lock. After the lock, the landing tool approves a docs-seat
    squash itself (docs_seat_squash, from the member subjects read under the lock); otherwise a rework carries the
    approval read under the lock before it (carry_squash_approval)."""
    host.require_v55("squash", team)
    fixes = _open_fixes(team, a)
    folder = host.existing_zone_folder(team, "squash", a.zone)
    key = f"zone/{a.zone}"
    origin = team.m.get("base", "main")
    with host.jj_failures(f"squash {a.zone}"), host.codeteam_jj.zit_lock(team.repo, key):
        members = host.member_descriptions(team, origin, key)
        subjects = host.squash_member_subjects(team, origin, key)
        approved = None
        changed = (host.squash_paths(team, origin, key)
                   if any(path for path, _ in host.DOC_LEVEL.findall(f"{members}\n{a.message or ''}")) else None)
        try:
            if change := host.codeteam_jj.squash_out(team.repo, folder, origin, key):
                approved = host.approved_commit(team, a.zone)
                relabel = {"message": host.with_doc_levels(a.message, members, changed)} if a.message else {}
                made = host.codeteam_jj.rework(team.repo, folder, origin, key,
                                               lock=lambda path: host.nullcontext(), **relabel)
            else:
                message = host.with_doc_levels(a.message or f"squash {key}", members, changed)
                made = host.codeteam_jj.squash(team.repo, folder, origin, key, message,
                                               lock=lambda path: host.nullcontext())
        except host.codeteam_jj.JjError as e:
            _exit_on_conflict(a.zone, e)
            host.exit_on_paused(f"squash {a.zone}", e)
            raise
    host.widen_zone_folder(team, a.zone, folder, wait=True)
    host.record_fixes(team, made.change_id, fixes, a.zone, made.commit_id)
    print(f"{'rework' if change else 'squash'} {made.change_id} {made.commit_id}")
    with host.jj_failures(f"squash {a.zone}"):
        if not host.docs_seat_squash(team, a.zone, subjects, made) and change:
            host.carry_squash_approval(team, a.zone, made, approved)


def _exit_on_conflict(zone: str, e: Exception) -> None:
    """Exit 2 (CONFLICT) naming the conflicted files when ccwuji's refusal is a conflict, as would-merge reports one;
    any other refusal returns, for jj_failures to exit 1. getattr: a JjError without a ccwuji answer has none."""
    answer = getattr(e, "answer", None)
    if not isinstance(answer, dict) or answer.get("outcome") != "conflict":
        return
    print(f"squash {zone}: conflicted")
    for path in answer.get("files") or []:
        print(f"  {path}")
    host.sys.exit(host.CONFLICT)


def _open_fixes(team: Team, a) -> list[str]:
    """a.fixes in the order given, or die (exit 1): a slow#N ID must be an open entry of the slow-tests follow-ups
    (load_slow_tests), any other ID an open finding. A namespace without fixes (a caller other than the parser) fixes
    none."""
    fixes = getattr(a, "fixes", None) or []
    slow_open = None
    for fid in fixes:
        if host.re.fullmatch(r"slow#\d+", fid):
            if slow_open is None:
                slow_open = {x.get("id") for x in host.load_slow_tests(team) if x.get("state") == "open"}
            if fid not in slow_open:
                host.die(f"squash {a.zone} --fixes {fid}: no open slow-tests follow-up {fid} "
                         f"({host.slow_tests_path(team)})", 1)
        elif (host.find_finding(team, fid) or {}).get("state") != "open":
            host.die(f"squash {a.zone} --fixes {fid}: no open finding {fid} (see findings --open)", 1)
    return fixes
