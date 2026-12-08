from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def widen_request_folder(team: Team, rec: dict, cfg: Path) -> tuple[str, ...]:
    """Add to a v5.5 request folder the paths request_folder_target gives for the record, and return those added.
    While ccwuji refuses the widen because its folders lock is held (`ccwuji need` takes it), it waits with no deadline
    (ccwuji_folder_retry). When the target differs from the record's paths, the record takes it once the widen has
    returned (uncommitted reads rec["paths"]); a failed widen saves nothing."""
    target = host.request_folder_target(team, rec)
    added = host.ccwuji_folder_retry(lambda: host.codeteam_jj.widen_folder(rec["tree"], target, config=cfg),
                                     f"folder-widen {rec['wo']}" if "wo" in rec else f"folder-widen {rec['tree']}")
    if target != rec["paths"]:
        rec["paths"] = target
        team.save_wo(rec)
    return added
