from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def bundle_settings(t, bundle, dst):
    """Merges the bundle's hooks/settings.json into dst/settings.json: its env values set, and each hook (with the
    guard hooks unless the manifest's zone_guard is false) added unless a group under that event with the same matcher
    already runs the script, the match generate.py's ensure_hooks makes."""
    spec = host.json.loads((bundle / "hooks" / "settings.json").read_text())
    path = dst / "settings.json"
    settings = host.json.loads(path.read_text()) if path.exists() else {}
    settings.setdefault("env", {}).update(spec.get("env", {}))
    hooks = settings.setdefault("hooks", {})
    entries = spec.get("hooks", []) + (spec.get("guard_hooks", []) if t.m.get("zone_guard", True) else [])
    scripts = host.TOOL_DIR / "share" / "claude-hooks"
    for entry in entries:
        groups = hooks.setdefault(entry["event"], [])
        matcher, script = entry["matcher"], entry["script"]
        if any(script in h.get("command", "") and g.get("matcher") == matcher
               for g in groups for h in g.get("hooks", [])):
            continue
        command = {"type": "command", "command": f"{host.sys.executable} {scripts}/{script}",
                   "timeout": entry["timeout"]}
        groups.append({**({"matcher": matcher} if matcher is not None else {}), "hooks": [command]})
    path.write_text(host.json.dumps(settings, indent=2) + "\n")
