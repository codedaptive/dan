from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_boundary(rec: dict, zone: str, cfg: Path) -> str:
    """The zone commit a request's own commits sit on, to record as zone_boundary. Only a join moves the zone onto a
    request's commits, so a request never joined (no "joined" in rec) has none of its own on the zone: a zone commit
    under its folder is another request's, or a squash carrying this request's changes, never one of its own commits,
    and the answer is zone. For a joined request (a folder kept after its
    join and joined again), its own commits are those after the recorded boundary (zone_boundary, else base) up to the
    folder's last commit (@-; under history "ccwuji", where the folder is a plain git worktree, HEAD); a set member's
    first commit is the merge with its partner zones and after a join the last commit also names each partner's
    side; the partners' history (`::(merge_parents[1:])`, and in jj `::` of partner_bound, which adds their current
    versions and the partner zones) is not the request's own, so it is left out. The
    recorded boundary is kept when zone, the zone commit read under the ZIT lock, is one of the request's own
    commits, or when the request has own commits and every one of them is already on the zone (its work landed,
    perhaps under another request's). Otherwise, or with no boundary recorded, zone: the request has work not on the
    zone and is (re)based onto zone, so commits other requests landed beneath it are not counted as its own."""
    boundary = rec.get("zone_boundary") or rec.get("base")
    if "joined" not in rec or not boundary:
        return zone
    tree, partners = rec["tree"], rec.get("merge_parents", [])[1:]
    if host.codeteam_jj.history() == "ccwuji":
        def own(*past: str) -> list[str]:
            return host.git(tree, "rev-list", "HEAD", "--not", boundary, *partners, *past).stdout.split()

        def zone_own() -> bool:
            return zone in own()
    else:
        # partner_bound also reaches a partner commit a partner's join rewrote under this folder since.
        bound = host.partner_bound(tree, rec, cfg) if partners else []
        mine = f"({boundary}..@-)" + (f" ~ ::({'|'.join(bound)})" if bound else "")

        def own(*past: str) -> list[str]:
            revset = f"{mine} ~ ::{past[0]}" if past else mine
            return host.codeteam_jj._log(tree, revset, "commit_id", cfg, None).split()

        def zone_own() -> bool:
            return bool(host.codeteam_jj._log(tree, f"{zone} & {mine}", "commit_id", cfg, None).strip())

    # own(zone): the own commits that are not ancestors of zone.
    if zone_own() or (own() and not own(zone)):
        return boundary
    return zone
