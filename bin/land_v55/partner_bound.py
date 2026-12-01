from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def partner_bound(tree: Path, rec: dict, cfg: Path) -> list[str]:
    """The revsets that bound a landing set member's partner side (SPEC v5.5 §17), so no partner commit is read as
    one of the request's own: each partner commit G1 last ran with (merge_parents[1:]), `change_id(<id>)` for each
    of them, and zone/<partner> for each partner. change_id reaches a recorded commit's current version, which
    differs when jj rewrote it since (a partner's join rebases its open folder's first commit off its merge onto its
    zone, and jj rebases this folder's merge onto the result), where no zone commit bounds it. With no partner
    commit recorded there is no jj call."""
    recorded = rec.get("merge_parents", [])[1:]
    changes = host.codeteam_jj._log(tree, "|".join(recorded), 'change_id ++ "\\n"', cfg, None).split() \
        if recorded else []
    return [*recorded, *(f"change_id({change})" for change in changes),
            *(f"zone/{p}" for p in rec.get("partners", []))]
