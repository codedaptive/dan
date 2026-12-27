class MissingRemote(Exception):
    """The repo has no remote of the name the manifest chose."""

    def __init__(self, remote: str) -> None:
        super().__init__(remote)
        self.remote = remote

    @property
    def label(self) -> str:
        return "origin" if self.remote == "origin" else f"heads_remote {self.remote}"
