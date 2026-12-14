"""The machine's 1-minute load average across one test run (LoadSpan)."""


class LoadSpan:
    """Load samples of one run, kept as the first, the last, their sum and their count rather than a list that
    grows with every hang-watch poll. Built with the start sample; each sample() adds one."""

    def __init__(self, load) -> None:
        self.load = load
        self.first = self.last = self.sum = self.load()
        self.count = 1

    def sample(self) -> None:
        self.last = self.load()
        self.sum += self.last
        self.count += 1

    def record(self) -> dict[str, float]:
        """The record's load keys, each to 1 place: the first sample, the last, and the mean of every sample."""
        return {"load_at_start": round(self.first, 1), "load_at_end": round(self.last, 1),
                "load_mean": round(self.sum / self.count, 1)}
