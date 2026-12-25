"""ManifestFault: a team manifest that is missing, unreadable or unparsable (SPEC v5.5 §8). Stdlib only."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ManifestFault:
    """The manifest file that failed and why."""
    manifest: str
    why: str

    @property
    def refusal(self) -> str:
        """One line naming the manifest and saying who fixes it."""
        return (f"`{self.manifest}` cannot be read ({' '.join(self.why.split())}): the guard refuses a staff session "
                "every tool but Read, Glob, Grep and the task list until it can; team setup is creator's to fix")
