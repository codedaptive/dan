class GlobUnread(ValueError):
    def __init__(self, word: str, bodies: list[str], by_name: bool = False, *, closable: bool = False) -> None:
        super().__init__(word)
        self.bodies = bodies
        self.by_name = by_name
        self.closable = closable
