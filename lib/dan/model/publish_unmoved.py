from dan.model.errors import JjError, PublishRefused


class PublishUnmoved(PublishRefused):
    def __init__(self, base: str, expected: str, position: str | None, message: str) -> None:
        JjError.__init__(self, message)
        self.base = base
        self.expected = expected
        self.position = position
