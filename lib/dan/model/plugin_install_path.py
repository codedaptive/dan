from .installed_plugins import installed_plugins


def plugin_install_path(record_text: str | None, plugin: str) -> str | None:
    for key, entries in (installed_plugins(record_text) or {}).items():
        if key.partition("@")[0] != plugin or not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            path = entry.get("installPath")
            if isinstance(path, str) and path:
                return path
    return None
