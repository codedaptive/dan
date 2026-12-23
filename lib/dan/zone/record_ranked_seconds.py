def record_ranked_seconds(seconds: dict[str, float]) -> dict[str, float]:
    return dict(sorted(((p, round(s, 2)) for p, s in seconds.items()), key=lambda item: -item[1]))
