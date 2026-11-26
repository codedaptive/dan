from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def publish_batch(team: Team, rec: dict, folder: Path, cfg: Path, step: str = "land-verdict") -> None:
    """G8 for a batch record (SPEC v5.5 §8 step 4): base moves once, to integration, only if it is still where this
    tool recorded it, the new position is recorded, and, when base moved from its recorded position, the team's live
    checkout moves onto base and, once it has moved, its loops restart (move_live_checkout) if the diff from the
    recorded base touches loop code (or there is no recorded base, or the diff or a program file cannot be read);
    each member's own approval (this squash's approval) is marked published (mark_approval_published). Refused:
    integration goes back to the base where it is now (reset_batch) and the batch lands again from G6 after
    accept-positions (exit 3). Then each member in order is saved alone in LANDING_FILE and handed to
    publish_landing, whose own publish is now a no-op move (base is already at integration, its recorded position), so
    it writes the member's PUBLISHED_FILE row, removes LANDING_FILE,
    prints `published <id> ...`, runs §9 for the member and moves the zones (a repeat move is a no-op). A member whose
    publish_landing exits (the zone moves failed after the publish, exit 1) does not stop the rest, so every member
    gets its row; the first such exit code is then raised. Each member's call names its own change ID, and its record
    carries review_commit, its own squash commit, so the review request reads that member's diff, not the batch's."""
    base = team.m.get("base", "main")
    base_ref = f"refs/heads/{base}"
    expected = (host.recorded_positions(team.dir / host.POSITIONS_FILE) or {}).get(base_ref)
    try:
        target = host.codeteam_jj.publish(folder, base, team.integration, expected, config=cfg)
    except host.codeteam_jj.PublishRefused as e:
        host.reset_batch(team, rec, folder, cfg, origin=e.position, step=step)
        host.die(f"publish refused: {e}; integration reset to {e.position}; once the orchestrator accepts the moved "
                 f"{base} (accept-positions), land the batch again from G6: land-change --all", host.GATE)
    host.record_positions(team, {base_ref: target}, "publish")
    if target != expected:
        host.move_live_checkout(team, expected, target)
    # Every member's before any zone moves: the first member's publish_landing moves every zone.
    for member in host.landing_members(rec):
        host.mark_approval_published(team, member["zone"], member["commit"])
    exit_code = None
    for member in host.landing_members(rec):
        record = {**member, "base": rec["base"], "time": rec["time"], "review_commit": member["commit"]}
        host.save_record(team.dir / host.LANDING_FILE, record)
        try:
            host.publish_landing(team, member["change_id"], record, folder, cfg, step)
        except SystemExit as e:
            exit_code = e.code if exit_code is None else exit_code
    if exit_code is not None:
        host.sys.exit(exit_code)
