from dan.ports.team import LandingTeam as Team


class HeldNotices:
    def __init__(self, team: Team) -> None:
        self._team = team
        self.notices: list[tuple[str, str, str]] = []

    def notify(self, to: str, kind: str, text: str) -> None:
        self.notices.append((to, kind, text))

    def __getattr__(self, name: str) -> object:
        return getattr(self._team, name)
