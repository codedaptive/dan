from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_boundary(rec: dict, zone: str, cfg: Path) -> str:
    """The zone commit a request's own commits sit on, to record as zone_boundary. The request's own commits are
    those after the recorded boundary (zone_boundary, else base) up to @-; a set member's first commit is the merge with
    its partner zones and after a join @- also names each partner zone's newest commit; the partners' history,
    `::(merge_parents[1:])`, is not the request's own, so it is left out. The recorded boundary is kept when zone,
    the zone commit read under the ZIT lock, is one of the request's own commits, or when the request has own commits
    and every one of them is already on the zone (its work landed, perhaps under another request's). Otherwise, or
    with no boundary recorded, zone: the request has work not on the zone and is (re)based onto zone, so commits
    other requests landed beneath it are not counted as its own."""
    boundary = rec.get("zone_boundary") or rec.get("base")
    if not boundary:
        return zone
    partners = rec.get("merge_parents", [])[1:]
    own = f"({boundary}..@-)" + (f" ~ ::({'|'.join(partners)})" if partners else "")

    def commits(revset: str) -> str:
        return host.codeteam_jj._log(rec["tree"], revset, "commit_id", cfg, None)

    if commits(f"{zone} & {own}") or (commits(own) and not commits(f"{own} ~ ::{zone}")):
        return boundary
    return zone
