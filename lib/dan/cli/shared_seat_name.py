class SharedSeatName(Exception):
    def __init__(self, name: str, keys: tuple[str, ...]) -> None:
        super().__init__(f"{name} is the name of seats {' and '.join(keys)}; name one by its seat key.")
        self.keys = keys
