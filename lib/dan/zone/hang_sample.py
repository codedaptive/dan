"""One hang-watch poll's sample for a test run: the machine load and the run's tree CPU."""


from dan.zone.load_span import LoadSpan


def hang_sample(pid: int, load: LoadSpan, *, ports) -> dict[int, float] | None:
    """The per-poll sampler hang_wait calls: its load sample rides the poll the hang watch already makes."""
    load.sample()
    return ports.tree_cpu(pid)
