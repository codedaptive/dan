from dan.model.team import Session


def session(self, name: str) -> Session | None:
    managed = next((seat for seat in self.sessions() if seat.key == name), None)
    if managed is not None:
        return managed
    seats = self.answering(name)
    return next((seat for seat in seats if seat.key == name), seats[0] if seats else None)
