from dan.model.history import ZoneMove


def move_decision(move: ZoneMove) -> str:
    if move.status in ("refused", "failed"):
        return f"{move.status}: {move.error}"
    if move.status == "settled":
        return "later"
    if move.status == "conflicted":
        decision = "paused"
    elif move.status == "moved" and (move.conflicts or move.squash == "conflicted"):
        decision = "moved with conflicts"
    else:
        return move.status
    paths = {path for files in move.conflicts.values() for path in files}
    return f"{decision}: {', '.join(sorted(paths))}" if paths else decision
