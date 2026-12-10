from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def mission_missing(t: Team) -> str | None:
    """new-team.md step 1: the team has a mission before any lane exists.

    The mission is the manifest's `mission` path when set (a relative path is read from the manifest's folder),
    else MISSION.md in the team's home. It is in place when that file holds at least one non-blank line; else the
    one line names the file to write and the manifest key that points elsewhere.
    """
    setting = t.m.get("mission")
    if setting:
        path = host.Path(setting).expanduser()
        if not path.is_absolute():
            path = t.manifest.parent / path
    else:
        path = t.home / "MISSION.md"
    if path.is_file() and path.read_text().strip():
        return None
    return (f"step 1, mission: write {path} from the mission template (docs/mission-template.md), or set "
            f"mission = \"<path>\" in {t.manifest}")
