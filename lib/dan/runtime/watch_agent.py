from __future__ import annotations

from .seats import Seats
from .transcript import Transcript


class WatchAgent(Seats, Transcript):
    def __init__(self, ports):
        super().__init__(ports)
        self.PROJECTS = self.home() / ".claude" / "projects"

    def default_max(self):
        """Seconds --max blocks by default: the session's Bash limit less a minute (codeteam sets 30 minutes since
        2026-11-02), at least 30; 540 s, under Claude Code's old 10-minute ceiling, when no limit is set (Bob,
        2026-11-05: fewer re-waits, and each re-wait is a turn that re-reads the waiting agent's context)."""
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
