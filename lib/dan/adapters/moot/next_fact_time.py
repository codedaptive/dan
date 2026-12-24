def next_fact_time(date: str, facts: list[dict]) -> str:
    n = 0
    for fact in facts:
        stamp = fact["event_time"]
        if stamp.startswith(date):
            hour, minute, second = map(int, (stamp[11:19] or "00:00:00").split(":"))
            n = max(n, hour * 3600 + minute * 60 + second + 1)
    return f"{date}T{n // 3600:02d}:{n // 60 % 60:02d}:{n % 60:02d}Z"
