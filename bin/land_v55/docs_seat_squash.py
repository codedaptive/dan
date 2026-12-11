from __future__ import annotations

host: object

DOCS_SUBJECT = "docs: follow squash "


def docs_seat_squash(team: Team, zone: str, subjects: list[str], made) -> bool:
    """Approve the zone's squash made (SPEC v5.5 §26 step 3) when its members' subjects are all docs-seat commits, it
    is comment-only and it would merge onto integration cleanly: save the approval as "docs-seat" under the approvals
    lock, print it and send the builder READY to land it now. True when it approved."""
    commit = made.commit_id
    if not subjects or not all(subject.startswith(DOCS_SUBJECT) for subject in subjects):
        return False
    if not host.comment_only_squash(team, commit):
        return False
    if not host.codeteam_jj.would_merge(team.repo, team.integration, commit,
                                        f"would-merge check {made.change_id}").clean:
        return False
    with host.approvals_lock(team):
        host.save_approval(team, zone, commit, "docs-seat", host.approved_commit(team, zone))
    print(f"approved {made.change_id} {commit} by the landing tool (docs, no review)")
    host.ready_to_builder(team, zone, made.change_id, commit, "it crosses no zone: land it now")
    return True
