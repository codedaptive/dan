"""turns_left: how many more turns fit in the context window at the recent growth."""


def turns_left(turns, window):
    """About how many more turns fit in the context window: the room left over the mean context growth per turn
    across up to the last 5 turns since the last compaction, rounded down, at least 0. None with fewer than 2 such
    turns, a growth of 0 or less, or no window."""
    contexts = []       # newest first
    for t in reversed(turns):
        if "compacted" in t or len(contexts) == 5:
            break
        contexts.append(t["context"])
    if window is None or len(contexts) < 2 or contexts[0] <= contexts[-1]:
        return None
    # The mean growth is (newest - oldest) / steps; multiplying through keeps it in integers, so the floor is exact.
    return max(0, (window - contexts[0]) * (len(contexts) - 1) // (contexts[0] - contexts[-1]))
