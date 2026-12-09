"""_argv_batches: split paths into argv-sized batches, for codeteam_jj's `ccwuji folder widen` and
`ccwuji folder request` calls."""

# macOS's ARG_MAX is 1 MiB for argv and the environment together, and ccwuji 0.9.1's `folder widen` and
# `folder request` take their paths in argv only. 64 KiB per call leaves the rest for the environment and the other
# arguments. widen is additive within a run, so the batches together widen what one call would; a request folder is
# made with the first batch and the rest are added with one `ccwuji need` each.
_BUDGET = 65536


def _argv_batches(paths, budget=_BUDGET) -> list[list[str]]:
    """paths in order, cut into batches whose sum of (UTF-8 length + 1) per path stays within budget; a path longer
    than budget is a batch by itself. No paths give []."""
    batches, size = [], 0
    for path in paths:
        cost = len(path.encode("utf-8")) + 1
        if not batches or size + cost > budget:
            batches.append([])
            size = 0
        batches[-1].append(path)
        size += cost
    return batches
