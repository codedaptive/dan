from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def trust_folders(paths):
    """Mark folders as trusted in ~/.claude.json, so a session started there
    opens without the "trust this folder" prompt. Running sessions also write
    that file, so this merges into a fresh read, writes atomically, and checks
    the flags stuck; it retries a few times if a session wrote over them."""
    # CODETEAM_CLAUDE_JSON lets the test suite use its own file.
    cfg_path = host.Path(host.os.environ.get("CODETEAM_CLAUDE_JSON", host.Path.home() / ".claude.json"))
    for attempt in range(5):
        cfg = host.json.loads(cfg_path.read_text())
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
        host.time.sleep(1.5)
    cfg = host.json.loads(cfg_path.read_text())
    still = [x for x in paths if not cfg.get("projects", {}).get(x, {}).get("hasTrustDialogAccepted")]
    if still:
        host.warn(f"{len(still)} folders still untrusted after retries")
    return len(paths) - len(still), 5
