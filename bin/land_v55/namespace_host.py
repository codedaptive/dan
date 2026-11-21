"""_Host: bin/codeteam-land's namespace as attributes, the object bind sets as each file's host."""


class _Host:
    """bin/codeteam-land's namespace as attributes, read at each access."""

    def __init__(self, namespace: dict) -> None:
        self._namespace = namespace

    def __getattr__(self, name: str) -> object:
        try:
            return self._namespace[name]
        except KeyError:
            raise AttributeError(name) from None

