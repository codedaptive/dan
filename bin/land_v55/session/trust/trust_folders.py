from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def trust_folders(paths):
    """Mark folders as trusted in ~/.claude.json, so a session started there
    opens without the "trust this folder" prompt. Running sessions also write
    that file, so this merges into a fresh read, writes atomically, and checks
    the flags stuck; it retries a few times if a session wrote over them.
    A missing file is created with the entries and one line naming it; a file
    that is not a JSON object is left untouched with one warning, and the call
    returns (0 trusted) so init carries on."""
    # CODETEAM_CLAUDE_JSON lets the test suite use its own file.
    cfg_path = host.Path(host.os.environ.get("CODETEAM_CLAUDE_JSON", host.Path.home() / ".claude.json"))
    created = not cfg_path.exists()
    for attempt in range(5):
        cfg = _read_config(cfg_path)
        if cfg is None:
            return 0, attempt
        projects = cfg.setdefault("projects", {})
        missing = [x for x in paths if not projects.get(x, {}).get("hasTrustDialogAccepted")]
        if not missing:
            return len(paths), attempt
        for x in missing:
            entry = projects.setdefault(x, {})
            entry["hasTrustDialogAccepted"] = True
            entry.setdefault("hasCompletedProjectOnboarding", True)
        tmp = cfg_path.with_name(cfg_path.name + ".codeteam-tmp")
        tmp.write_text(host.json.dumps(cfg, indent=2))
        tmp.replace(cfg_path)
        if created:
            host.say_line(f"created {cfg_path} with {len(missing)} trusted folders")
            created = False
        host.time.sleep(1.5)
    cfg = _read_config(cfg_path) or {}
    still = [x for x in paths if not cfg.get("projects", {}).get(x, {}).get("hasTrustDialogAccepted")]
    if still:
        host.warn(f"{len(still)} folders still untrusted after retries")
    return len(paths) - len(still), 5


def _read_config(cfg_path):
    """The file's object, {} when it is missing, or None (after one warning) when it is not a JSON object:
    rewriting a file in a shape this code does not know could lose the user's settings."""
    if not cfg_path.exists():
        return {}
    try:
        cfg = host.json.loads(cfg_path.read_text())
    except ValueError:
        cfg = None
    if isinstance(cfg, dict):
        return cfg
    host.warn(f"{cfg_path} is not a JSON object; left it untouched, so no folders were trusted")
    return None
