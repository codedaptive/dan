from functools import partial

from dan.model.team import Session
from .team_external_seat import external_seat


def seat(self, name: str) -> Session | None:
    managed = self.session(name)
    if managed is not None:
        return managed
    data = self.data
    lanes = self.team_json()["lanes"]
    expand = partial(self.ports.files.expanduser, strict=True)
    for key in data.seats:
        if key in data.staff:
            continue
        candidate = external_seat(data.manifest, data.root, key, data.assistants[key], lanes, expand)
        if candidate.answers(name):
            return candidate
    return None
