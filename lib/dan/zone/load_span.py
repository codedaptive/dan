class LoadSpan:
    def __init__(self, load) -> None:
        self.load = load
        self.first = self.last = self.sum = self.load()
        self.count = 1

    def sample(self) -> None:
        self.last = self.load()
        self.sum = None if self.sum is None or self.last is None else self.sum + self.last
        self.count += 1

    def record(self) -> dict[str, float | None]:
        if self.sum is None:
            return dict.fromkeys(("load_at_start", "load_at_end", "load_mean"))
        return {"load_at_start": round(self.first, 1), "load_at_end": round(self.last, 1),
                "load_mean": round(self.sum / self.count, 1)}
