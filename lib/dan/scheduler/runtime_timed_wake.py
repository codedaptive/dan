from dan.patrol.timed_wake_seats import timed_wake_seats


def timed_wake(self, st: dict, now: float) -> None:
    try:
        for name, minutes in timed_wake_seats(
            self.team, on_error=lambda name, error: _log_once(self.log, st.setdefault(name, {}), str(error))
        ).items():
            session = self.team.session(name)
            if session is None:
                _log_once(self.log, st.setdefault(name, {}), f"no session for {name}")
                continue
            _wake_if_due(self, session, st.setdefault(session.key, {}), minutes, now)
    except Exception as error:
        self.log(f"timed wake: {type(error).__name__}: {error}")


def _log_once(log, rec, text):
    if rec.get("timed_wake_error") != text:
        log(f"timed wake: {text}")
        rec["timed_wake_error"] = text


def _wake_if_due(self, session, rec, minutes, now):
    if now - rec.setdefault("timed_wake_at", now) < minutes * 60:
        return
    if self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)():
        return
    if getattr(self.team, "held", lambda _key: False)(session.key):
        return
    previous = rec.get("timed_wake_mid")
    if previous is not None and any(row["id"] == previous for row in self.store.pending(session.key, held=True)):
        return
    mid = self.store.add(session.key, "codeteam", "REQUEST", session.display, session.key,
                         f"Timed check (every {minutes} min): do your full check.")
    rec["timed_wake_at"] = now
    rec["timed_wake_mid"] = mid
    self.log(f"{session.key}: timed wake #{mid}")
