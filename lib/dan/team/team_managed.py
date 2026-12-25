from dan.model.team import Session


def managed(self, name: str) -> Session | None:
    for s in self.sessions():
        if s.answers(name):
            return s
    return None
