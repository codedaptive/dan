import json
import tomllib
from pathlib import Path

from .config_path import config_path


def add_team(ports, manifest, autostart: bool = False, path=None) -> bool:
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
        config_path(ports) if ports.environ.get("HERDR_PLUGIN_CONFIG_DIR")
        else ports.home / ".config" / "herdr" / "plugins" / "config" / "codeteam.v2" / "teams.toml")
    resolved = ports.files.resolve(ports.expand(manifest))
    existing = ports.files.read_bytes(target) if ports.files.exists(target) else b""
    if any(ports.files.resolve(ports.expand(t["manifest"])) == resolved
           for t in tomllib.loads(existing.decode()).get("team", []) if t.get("manifest")):
        return False
    lead = b"\n" if existing and not existing.endswith(b"\n") else b""
    block = (f"[[team]]\nmanifest = {json.dumps(str(ports.cwd / ports.expand(manifest)), ensure_ascii=False)}\n"
             f"autostart = {str(autostart).lower()}\n")
    ports.files.ensure_folder(target.parent)
    destination = ports.files.resolve(target) if ports.files.is_link(target) else target
    ports.files.write_atomic(destination, existing + lead + block.encode(), preserve_mode=True)
    return True
