"""The workspace folders a Cargo.lock change reaches (D486, Orc-Tessera #4362).

Reach (bin/codeteam-land) turns a Cargo.lock in no zone's scope into the crates it changes, instead of every zone:
tessera's lock-tool-status-fork-lines ran 55 steps over 7 zones for one added line. A changed workspace package (no
`source`) reaches its own folder; a changed external package (with a `source`) reaches every workspace package in the
new lock that depends on it, directly or through other packages.
"""
import tomllib


def _packages(text: str) -> dict[tuple[str, str], dict]:
    return {(p["name"], p["version"]): p for p in tomllib.loads(text).get("package", [])}


def _matches(entry: str, packages: dict[tuple[str, str], dict]) -> list[tuple[str, str]]:
    """The keys a dependencies entry ("name", "name version" or "name version (source)") names."""
    name, *rest = entry.split(" ")
    return [k for k in packages if k[0] == name and (not rest or k[1] == rest[0])]


def _reaches(start: tuple[str, str], targets: set[tuple[str, str]], packages: dict[tuple[str, str], dict]) -> bool:
    """Whether the transitive dependencies of `start` include any of `targets`."""
    seen: set[tuple[str, str]] = set()
    stack = [start]
    while stack:
        for dep in (d for e in packages[stack.pop()].get("dependencies", []) for d in _matches(e, packages)):
            if dep in targets:
                return True
            if dep not in seen:
                seen.add(dep)
                stack.append(dep)
    return False


def lock_changed_folders(old_text: str, new_text: str, package_folders: dict[str, str | None]) -> list[str] | None:
    """Sorted unique folders of the workspace packages the change from `old_text` to `new_text` reaches; [] when the
    locks hold the same packages; None when a lock does not parse, or a reached package has no usable folder in
    `package_folders` (missing, None, "." or "")."""
    try:
        old, new = _packages(old_text), _packages(new_text)
    except tomllib.TOMLDecodeError:
        return None
    changed = [k for k in old.keys() | new.keys() if old.get(k) != new.get(k)]
    names = {k[0] for k in changed if "source" not in (new.get(k) or old[k])}
    external = {k for k in changed if "source" in (new.get(k) or old[k])}
    if external:
        names |= {k[0] for k, p in new.items() if "source" not in p and _reaches(k, external, new)}
    folders = {package_folders.get(n) for n in names}
    if folders & {None, ".", ""}:
        return None
    return sorted(folders)
