class MissingRemote(Exception):
    """The repo has no remote of the name the manifest chose; key is heads_remote, or origin for the default."""

    def __init__(self, remote: str, key: str) -> None:
        super().__init__(remote)
        self.remote = remote
        self.key = key
