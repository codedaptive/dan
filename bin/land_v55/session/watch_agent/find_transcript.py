host: object  # set by bin/watch-agent before this file runs: its globals, read at call time

__all__ = ('PROJECTS', 'find_transcript')

PROJECTS = host.Path.home() / ".claude" / "projects"


def find_transcript(agent_id):
    """Newest transcript matching the id. Accepts a full or partial id."""
    hits = sorted(host.PROJECTS.glob(f"*/*/subagents/agent-{agent_id}*.jsonl"),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    if not hits:
        hits = sorted(host.PROJECTS.glob(f"*/*/subagents/*{agent_id}*.jsonl"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
    return hits[0] if hits else None
