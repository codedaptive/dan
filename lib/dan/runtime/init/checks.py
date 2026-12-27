from __future__ import annotations

import json
from pathlib import Path

from dan.ports.session import RuntimePorts
from dan.ports.files import is_file
from dan.manifest.claude_config_folder import claude_config_folder


def mission_missing(ports: RuntimePorts, t) -> str | None:
    """new-team.md step 1: the team has a mission before any lane exists.

    The mission is the manifest's `mission` path when set (a relative path is read from the manifest's folder),
    else MISSION.md in the team's home. It is in place when that file holds at least one non-blank line; else the
    one line names the file to write and the manifest key that points elsewhere.
    """
    setting = t.m.get("mission")
    if setting:
        path = ports.expand(Path(setting))
        if not path.is_absolute():
            path = t.manifest.parent / path
    else:
        path = t.home / "MISSION.md"
    if is_file(ports.files, path) and ports.files.read_text(path).strip():
        return None
    return (f"step 1, mission: write {path} from the mission template (docs/mission-template.md), or set "
            f"mission = \"<path>\" in {t.manifest}")


def repo_access_missing(ports: RuntimePorts, t) -> str | None:
    """new-team.md step 2: the repo has a reachable origin and gh is installed and signed in.

    Checked in order, the first failure returned: origin is set, origin answers ls-remote, gh is found, and
    `gh auth status` succeeds. gh is CODETEAM_GH when set, else gh on PATH: bin/codeteam puts /opt/homebrew/bin
    first on PATH, so a test cannot shadow gh with a PATH stub (the same pattern as CODETEAM_CODEGRAPH).
    """
    def git(*words: str):
        return ports.proc.capture(['git', '-C', str(t.repo), *words])

    got = git("remote", "get-url", "origin")
    if got.returncode != 0:
        return (f"step 2, repo: {t.repo} has no origin; gh repo create codedaptive/{t.repo_name} --private, then "
                f"git -C {t.repo} remote add origin https://github.com/codedaptive/{t.repo_name}.git")
    listed = git("ls-remote", "origin")
    if listed.returncode != 0:
        reason = next(iter(listed.stderr.strip().splitlines()), "")
        return (f"step 2, repo: origin {got.stdout.strip()} is not reachable ({reason}); "
                f"fix the remote or run gh auth login")
    gh = ports.env.get("CODETEAM_GH") or ports.which("gh")
    if gh is None:
        return "step 2, repo: gh is not installed; brew install gh, then gh auth login"
    if ports.proc.capture([gh, 'auth', 'status']).returncode != 0:
        return "step 2, repo: gh is not authenticated; run gh auth login"
    return None


# The moot memory tools agents call in ordinary work; none of them may wait on a permission prompt.
DAILY_MOOT = ("__moot_memory_search", "__moot_file_memory", "__moot_fact_search", "__moot_file_fact", "__moot_memory_get")


def claude_settings_missing(ports: RuntimePorts, t) -> str | None:
    """new-team.md step 9: the global settings allow the moot memory tools agents use daily and ask for none.

    Reads settings.json in the Claude config folder at call time: CLAUDE_CONFIG_DIR from the manifest env, else the
    process env, else ~/.claude. It is in place when it parses as JSON, an entry of
    permissions.allow contains "moot_memory_search", and permissions.ask holds none of the daily tools (DAILY_MOOT);
    asking for the rare heavy ones (reindex, dream, migrations, vault moves) is Bob's choice and stays.
    The file is Bob's, so init only names what it must hold.
    """
    exports = {k: t.expand(v) for k, v in t.env.items()}
    settings = claude_config_folder(exports, ports.env, ports.expand("~"), t.root) / "settings.json"
    try:
        permissions = json.loads(ports.files.read_text(settings)).get("permissions") or {}
    except (OSError, ValueError):
        permissions = {}
    allowed = any("moot_memory_search" in entry for entry in permissions.get("allow") or [])
    asked = any(entry.endswith(tool) for entry in permissions.get("ask") or [] for tool in DAILY_MOOT)
    if allowed and not asked:
        return None
    return (f"step 9, settings: {settings} (Bob's) must allow the moot memory tools agents use daily "
            "(for example mcp__plugin_mootx01_memory__moot_memory_search in permissions.allow) and ask for none of them")


def hand_step_missing(ports: RuntimePorts, t) -> str | None:
    """The first new-team.md hand step not in place: mission (step 1), repo and gh (step 2), Claude settings
    (step 9). Init cannot do these itself, so it stops before any write with the one line saying what to supply;
    the checks after a miss are not run. The settings step is a new team's only (Bob, 2026-12-13: adding a lane to a
    running team does not wait on it; its agents already run).
    """
    new = not ports.files.exists(t.sessions_file)
    checks = (mission_missing, repo_access_missing) + ((claude_settings_missing,) if new else ())
    for check in checks:
        line = check(ports, t)
        if line is not None:
            return line
    return None
