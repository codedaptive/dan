from pathlib import Path


def link(self, dst: Path, src: Path, quiet=False, *, missing_only=False) -> bool:
    """Make dst a symlink to src. True when it made or replaced the link; False when it was already
    right or a real file or folder is in place (that one is left alone, and warned about unless quiet).
    With missing_only, anything already at dst, a link included, is left alone without a warning."""
    if missing_only and (self.ports.files.is_link(dst) or self.ports.files.exists(dst)):
        return False
    if self.ports.files.is_link(dst):
        if Path(self.ports.files.link_target(dst)) == src:
            return False
        self.ports.files.remove(dst)
    elif self.ports.files.exists(dst):
        if not quiet:
            self.warn(f"{dst} is a real file or folder; left in place")
        return False
    self.ports.files.symlink(dst, src)
    return True
