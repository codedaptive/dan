import json
import re
from pathlib import Path

from dan.ports.files import Files


def memory_plugin_installed(files: Files, home: Path) -> bool:
    try:
        record = json.loads(files.read_text(home / ".claude" / "plugins" / "installed_plugins.json"))
    except (OSError, ValueError):
        return False
    plugins = record.get("plugins") if isinstance(record, dict) else None
    return isinstance(plugins, dict) and any(
        re.fullmatch(r"mo{2}tx\d+(-[a-z]+)?", key.partition("@")[0]) for key in plugins
    )
