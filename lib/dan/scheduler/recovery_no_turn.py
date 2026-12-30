"""Runtime's recovery fence in rec["no_turn"]: the seat's mail waits until every cause has its own proof."""


def _recovery_kinds(rec: dict) -> list[str]:
    """The causes in the order they joined. Saved state may hold one name, or a start's time for "startup"."""
    marker = (rec.get("no_turn") or {}).get("recovery")
    if marker is None:
        return []
    if isinstance(marker, list):
        return marker
    return [marker if isinstance(marker, str) else "startup"]


def recovery_no_turn(rt, key: str, rec: dict, kind: str, why: str, now: float) -> None:
    """`kind` is "startup", "codex-binding" or "compaction". A seat has one episode, logged when it opens; a later
    cause joins it with no second line. "ordinary" marks an episode that was open before its first recovery cause."""
    if episode := rec.get("no_turn"):
        if "recovery" not in episode:
            episode["ordinary"] = True
        if kind not in (kinds := _recovery_kinds(rec)):
            episode["recovery"] = [*kinds, kind]
        return
    rec["no_turn"] = {"seq": rec.get("seq"), "prompt": None, "since": now, "recovery": [kind]}
    rt.log(f"fault: {key}: {why}")


def clear_recovery_no_turn(rec: dict, kind: str) -> bool:
    """Remove that cause alone; False when it is not there. The episode goes with its last cause, except an
    ordinary one, which is left as it was."""
    if kind not in (kinds := _recovery_kinds(rec)):
        return False
    episode = rec["no_turn"]
    if left := [other for other in kinds if other != kind]:
        episode["recovery"] = left
    elif episode.pop("ordinary", False):
        del episode["recovery"]
    else:
        del rec["no_turn"]
    return True
