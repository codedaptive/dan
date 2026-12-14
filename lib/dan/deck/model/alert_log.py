"""The alerts one deck session has seen, each kept with the time it was first seen."""


class AlertLog:
    """The alerts of one deck session: one line per key, kept after its condition clears, with the time it was
    first seen."""

    def __init__(self):
        self._seen = {}

    def update(self, current, now):
        for alert in current:
            self._seen.setdefault(alert["key"], {**alert, "since": alert.get("since", now)})
        return sorted(reversed(list(self._seen.values())), key=lambda a: -a["since"])
