from dan.paths.new_stored_names import NEW_STORED

from .timed_wake import timed_wake as _decision


def timed_wake(self, st: dict, now: float) -> None:
    try:
        if self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)():
            return
        for s in self.team.sessions():
            assistant = self.team.data.assistants.get(s.key, {})
            if "timed_wake_min" not in assistant:
                continue
            _wake_seat(self, s, assistant["timed_wake_min"], st.setdefault(s.key, {}), now)
    except Exception as e:
        self.log(f"timed wake: {type(e).__name__}: {e}")


def _wake_seat(self, s, period: object, rec: dict, now: float) -> None:
    mid = rec.get("timed_wake_mid")
    row = self.store.get(mid) if mid is not None else None
    action = _decision(period, rec, now, waiting=row is not None and row["state"] in ("queued", "held"))
    if action == "invalid":
        logged = rec.setdefault("timed_wake_invalid", [])
        if repr(period) not in logged:
            self.log(f"{s.key}: invalid timed_wake_min: {period!r}")
            logged.append(repr(period))
        return
    if action is None or self.team.held(s.key):
        return
    if action == "send":
        rec["timed_wake_mid"] = self.store.add(
            s.key, NEW_STORED.sender, "REQUEST", s.display, s.key, f"Timed check (every {period} min): do your full check."
        )
    rec["timed_wake_at"] = now
