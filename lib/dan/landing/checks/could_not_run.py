from __future__ import annotations

from dan.landing.checks.did_not_build import did_not_build
from dan.ports.landing import LandingPorts

COULD_NOT_RUN, ENGINE_FAILED = 2, 5
TAIL = 12


class CouldNotRun(Exception):
    """The check could not run: why, the run's stderr and stdout to show the tail of, and the exit code."""

    mode = "compare"
    base_unreadable = False

    def __init__(self, why: str, stderr: str = "", stdout: str = "", code: int = COULD_NOT_RUN):
        self.crates = did_not_build(stdout, stderr) if code == ENGINE_FAILED else []
        if self.crates:
            why += f"; did not build: {', '.join(self.crates)} (tool fault)"
        super().__init__(why)
        self.why, self.stderr, self.stdout, self.code = why, stderr, stdout, code

    def refuse(self, ports: LandingPorts, prefix: str) -> int:
        """Print the last TAIL lines of stdout then of stderr, then `<prefix>: REFUSED: the check could not run: <why>`;
        return the exit code."""
        for line in self.stdout.splitlines()[-TAIL:] + self.stderr.splitlines()[-TAIL:]:
            ports.output(f"  {line}")
        ports.output(f"{prefix}: REFUSED: the check could not run: {self.why}")
        return self.code
