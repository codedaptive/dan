class GlobUnread(ValueError):
    """An unreadable qualifier word and the exec bodies read before the failure."""

    def __init__(self, word: str, bodies: list[str], by_name: bool = False) -> None:
        super().__init__(word)
        self.bodies = bodies
        self.by_name = by_name
