from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def waiting_squashes(team: Team) -> list[str]:
    """The approved squashes the next land-change batch lands, in batch order (SPEC v5.5 §8): one line each, with
    when it was approved and at which commit."""
    lines = []
    for change_id in host.batch_queue(team, host.jj_config(team)):
        rec = host.approval_record(team, change_id)
        lines.append(f"{change_id}  approved {rec['approved']} at {rec['commit_id']}  waits for land-change")
    return lines
