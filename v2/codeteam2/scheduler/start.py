from dan.model.scheduler import START_GRACE_S

from codeteam2.start_or_hold import start_or_hold


def start(self, s, st: dict, now: float, what: str) -> str | None:
    if self.team.held(s.key):
        return f"docs: {s.display} is held; job {what} waits"
    if now - (st.get(s.key, {}).get("starting_at") or 0) >= START_GRACE_S:
        start_or_hold(self, s, st, now)
    return None
