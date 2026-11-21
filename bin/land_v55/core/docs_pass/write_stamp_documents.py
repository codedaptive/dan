# write_stamp_documents: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def write_stamp_documents(tree: Path, take: list[dict], targets: dict) -> dict:
    logs = {}
    today = dt.date.today().isoformat()
    for file, version in sorted(targets.items()):
        text = (tree / file).read_text()
        if version != _version(text):
            text = _set_front(text, version, today)
        text, section = take_changelog_section(text)
        (tree / file).write_text(text)
        log = logs.setdefault(changelog_path(file), {"moved": [], "version": version, "wos": []})
        log["version"] = max(log["version"], version)
        if section:
            log["moved"].append((file, section))
        for row in take:
            if file in row["docs"] and row not in log["wos"]:
                log["wos"].append(row)
    return logs
