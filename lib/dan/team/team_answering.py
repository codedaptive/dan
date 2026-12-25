from functools import partial

from dan.model.team import Session
from .team_external_seat import external_seat


def answering(self, name: str) -> list[Session]:
    data = self.data
    lanes = self.team_json()["lanes"]
    expand = partial(self.ports.files.expanduser, strict=True)
    seats = {seat.key: seat for seat in self.sessions()}
    for key in data.seats:
        if key not in data.staff:
            seats[key] = external_seat(data.manifest, self.product, data.root, key, data.assistants[key],
                                       lanes, expand)
    order = [*data.seats, *(key for key in seats if key not in data.seats)]
    return [seats[key] for key in order if key in seats and seats[key].answers(name)]
