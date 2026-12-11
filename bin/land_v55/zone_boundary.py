from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_boundary(rec: dict, zone: str) -> str:
    """The zone commit a request's own commits sit on, to record as zone_boundary. Only a join moves the zone onto a
    request's commits, so a request never joined (no "joined" in rec) has none of its own on the zone: a zone commit
    under its folder is another request's, or a squash carrying this request's changes, never one of its own commits,
    and the answer is zone. For a joined request (a folder kept after its join and joined again), its own commits are
    those after the recorded boundary (zone_boundary, else base) up to the folder's HEAD, less the history of any
    partner commits merge_parents[1:] names. The recorded boundary is kept when zone, the zone commit read under the
    ZIT lock, is one of the request's own commits, or when the request has own commits and every one of them is
    already on the zone (its work landed, perhaps under another request's). Otherwise, or with no boundary recorded,
    zone: the request has work not on the zone and is (re)based onto zone, so commits other requests landed beneath
    it are not counted as its own."""
    boundary = rec.get("zone_boundary") or rec.get("base")
    if "joined" not in rec or not boundary:
        return zone
    tree, partners = rec["tree"], rec.get("merge_parents", [])[1:]

    def own(*past: str) -> list[str]:
        return host.git(tree, "rev-list", "HEAD", "--not", boundary, *partners, *past).stdout.split()

    # own(zone): the own commits that are not ancestors of zone.
    if zone in own() or (own() and not own(zone)):
        return boundary
    return zone
