COULD_NOT_RUN = 2


class CouldNotRun(Exception):
    """The check could not run: why, cctao's stderr and stdout to show the tail of, and the exit code."""

    def __init__(self, why: str, stderr: str = "", stdout: str = "", code: int = COULD_NOT_RUN) -> None:
        super().__init__(why)
        self.why, self.stderr, self.stdout, self.code = why, stderr, stdout, code
