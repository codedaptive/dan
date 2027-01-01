from pathlib import Path


def link_ignored_claude(
    self, d: Path, claude: Path, entries, memory_dir: Path, quiet, *, missing_only=False
) -> bool:
    """Link the team's entries into a new .claude or one codeteam made, hidden by its own .gitignore. True when it
    changed anything. With missing_only, no occupied name is replaced."""
    changed = False
    if not self.ports.files.exists(d):
        self.ports.files.ensure_folder(d)
        changed = True
    gi = d / ".gitignore"
    if not self.ports.files.exists(gi):
        self.ports.files.write_text(gi, "*\n")
        changed = True
    for e in entries:
        if self.ports.files.exists(claude / e):
            changed |= self.link(d / e, claude / e, quiet, missing_only=missing_only)
    changed |= self.link(d / "agent-memory", memory_dir, quiet, missing_only=missing_only)
    return changed
