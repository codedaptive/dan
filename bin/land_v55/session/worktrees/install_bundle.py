from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _named(paths):
    return {p.name: p for p in paths}


def _sources(t, bundle):
    agents = _named(sorted((bundle / "agents").glob("*.md")))
    if t.m.get("review") == "fold":
        agents.update(_named(sorted((bundle / "variants" / "fold" / "agents").glob("*.md"))))
    commands = bundle / "commands"
    return {"agents": agents,
            "skills": _named(p for p in (bundle / "skills").iterdir() if p.is_dir()),
            "rules": _named((bundle / "rules").glob("*.md")),
            "commands": _named(commands.iterdir()) if commands.is_dir() else {}}


def install_bundle(t, bundle, dst):
    """Installs the agents bundle into the claude home dst, the way generate.py's install does: catalog.json lists
    what the last install placed, so a re-run replaces or removes only recorded names, and the record is written last
    (temp file, then os.replace) so an interrupted install leaves the old one."""
    record = dst / "catalog.json"
    old = host.json.loads(record.read_text())["files"] if record.exists() else {}
    files = {}
    for folder, sources in _sources(t, bundle).items():
        fill = (lambda text: host.fill_rule_template(t, text)) if folder == "rules" else None
        files[folder] = host.sync_bundle_folder(sources, dst / folder, old.get(folder, []), fill)
    (dst / "hooks").mkdir(exist_ok=True)
    host.shutil.copy2(bundle / "hooks" / "effort-ladders.json", dst / "hooks" / "effort-ladders.json")
    host.shutil.copy2(bundle / "models.json", dst / "models.json")
    files.update({"hooks": ["effort-ladders.json"], ".": ["models.json"]})
    host.bundle_settings(t, bundle, dst)
    manifest = bundle / "manifest.json"
    commit = host.json.loads(manifest.read_text()).get("catalog_commit") if manifest.exists() else None
    tmp = dst / "catalog.json.tmp"
    tmp.write_text(host.json.dumps({"product": t.product, "catalog_commit": commit,
                                    "installed_at": host.datetime.now().isoformat(timespec="seconds"),
                                    "files": files}, indent=2) + "\n")
    host.os.replace(tmp, record)
    host.say_line(f"claude home: installed {bundle}")
