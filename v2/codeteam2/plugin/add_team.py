import json
import os
import stat
import tempfile
import tomllib
from pathlib import Path

from .config_path import config_path


def add_team(manifest, autostart: bool = False, path=None) -> bool:
    """Append a [[team]] entry for manifest to the plugin's teams.toml unless one already resolves to it.

    True when it wrote. The bytes already in the file are kept as they are: the block is appended, never
    re-serialised, and the file is replaced atomically with its mode kept (0644 when new); when teams.toml is a
    symlink, its target is replaced and the link stays. The presence check compares resolved paths, but the
    entry written is the manifest's absolute path as given, symlinks kept, so a linked teams/<team>.toml stays
    named as written. Without path, the file is config_path() under herdr (HERDR_PLUGIN_CONFIG_DIR set), else
    herdr's plugin config folder for codeteam.v2, which is what the team check reads: init runs outside herdr,
    where config_path() would name a different file.
    """
    target = Path(path) if path else (
        config_path() if os.environ.get("HERDR_PLUGIN_CONFIG_DIR")
        else Path.home() / ".config" / "herdr" / "plugins" / "config" / "codeteam.v2" / "teams.toml")
    resolved = Path(manifest).expanduser().resolve()
    existing = target.read_bytes() if target.exists() else b""
    if any(Path(t["manifest"]).expanduser().resolve() == resolved
           for t in tomllib.loads(existing.decode()).get("team", []) if t.get("manifest")):
        return False
    lead = b"\n" if existing and not existing.endswith(b"\n") else b""
    block = (f"[[team]]\nmanifest = {json.dumps(str(Path(manifest).expanduser().absolute()), ensure_ascii=False)}\n"
             f"autostart = {str(autostart).lower()}\n")
    target.parent.mkdir(parents=True, exist_ok=True)
    _replace(target.resolve() if target.is_symlink() else target, existing + lead + block.encode())
    return True


def _replace(target: Path, data: bytes) -> None:
    """Write data to a temp file beside target, give it target's mode (0644 when new), then os.replace it on."""
    mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o644
    fd, temp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(temp, mode)
        os.replace(temp, target)
    except BaseException:
        os.unlink(temp)
        raise
