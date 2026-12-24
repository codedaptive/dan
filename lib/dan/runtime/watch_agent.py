from __future__ import annotations

from .seats import Seats
from .transcript import Transcript


class WatchAgent(Seats, Transcript):
    def __init__(self, ports):
        super().__init__(ports)
        self.PROJECTS = self.home() / ".claude" / "projects"

    def default_max(self):
        try:
            return max(30, int(self.ports.env["BASH_DEFAULT_TIMEOUT_MS"]) // 1000 - 60)
        except (KeyError, ValueError):
            return 540

    def find_transcript(self, agent_id):
        """Newest transcript matching the id. Accepts a full or partial id."""
        hits = sorted(
            self.ports.files.glob(self.PROJECTS, f"*/*/subagents/agent-{agent_id}*.jsonl"),
            key=lambda p: self.ports.files.info(p).mtime,
            reverse=True,
        )
        if not hits:
            hits = sorted(
                self.ports.files.glob(self.PROJECTS, f"*/*/subagents/*{agent_id}*.jsonl"),
                key=lambda p: self.ports.files.info(p).mtime,
                reverse=True,
            )
        return hits[0] if hits else None
