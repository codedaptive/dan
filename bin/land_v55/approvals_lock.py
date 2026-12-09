from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


@host.contextmanager
def approvals_lock(team: Team) -> Iterator[None]:
    """An exclusive flock on team.dir / "approvals.lock" for the block only. It serialises an approval's removal
    (drop_approval) with a moved zone's re-record (rerecord_if_approved), which runs after the landing lock is released
    (SPEC v5.5 §9: a move never waits for a landing), so a re-record cannot bring back an approval dropped while the
    zone moved. G8 (publish_landing, publish_batch) holds it from its second review read through the move of base (jj,
    or the push under ccwuji), so an approval dropped during that window waits for the move; send-back holds it across
    its git read of base and its record write, squash-withdraw across its git read of base and its withdrawal record's
    write (and again to remove that record when the withdraw fails after that write with the squash still out),
    sent-back-drop across its record's read and write, and G6's check_landing_approval across the re-read and save of
    a kept approval, before the squash's landing-hold lock is taken; approve holds it around each save of an approval
    (cmd_approve), and its re-record (rerecord_approval) across the re-read and save of a kept approval. The flock is
    not re-entrant: nothing run inside it takes it again, and the landing lock is never taken inside it (the order is landing, then approvals; the
    landing-hold lock is never held around it)."""
    with host.file_lock(team.dir / "approvals.lock"):
        yield
