from __future__ import annotations

import json
import re
import shlex

from dan.ports.session import Session
from dan.runtime.init.codex_home import codex_home
from dan.runtime.provision import Provision


def codex_plugin(session: Session, t) -> bytes:
    files = session.ports.files
    data = _hooks(session.ports)
    plugins = codex_home(t) / "plugins" / "cache"
    cache = plugins / f"ccdan@dan-{t.product}"
    files.ensure_folder(cache)
    version = max((name for name in files.list_folder(cache) if re.fullmatch(r"\d+(\.\d+)*", name)),
                  key=lambda name: [int(part) for part in name.split(".")], default="1.0.0")
    folder = cache / version
    files.ensure_folder(folder / "hooks")
    files.ensure_folder(folder / ".codex-plugin")
    files.write_atomic(folder / "hooks" / "hooks.json", data)
    manifest = {"name": "ccdan", "version": version, "hooks": "./hooks/hooks.json"}
    files.write_atomic(folder / ".codex-plugin" / "plugin.json", json.dumps(manifest, indent=2) + "\n")
    native = plugins / f"dan-{t.product}" / "ccdan"
    files.ensure_folder(native.parent)
    Provision.link(session, native, cache)
    return data


def _hooks(ports) -> bytes:
    mapping = json.loads(ports.files.read_text(ports.checkout / "share" / "claude-hooks" / "codex-map.json"))
    entry = str(ports.checkout / mapping["entry"])
    events: dict[str, list] = {}
    for item in mapping["entries"]:
        command = shlex.join([ports.python, entry, item["hook"], *item["args"]])
        group = {"hooks": [{"type": "command", "command": command, "timeout": item["timeout"]}]}
        if item["matcher"] is not None:
            group["matcher"] = item["matcher"]
        events.setdefault(item["event"], []).append(group)
    return (json.dumps({"hooks": events}, indent=2) + "\n").encode()
