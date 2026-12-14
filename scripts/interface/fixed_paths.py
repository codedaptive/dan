"""Repo paths that things outside the code name by path, so moving them breaks those things.

Read: every hook "command" in the teams' .claude/settings.json (a team folder and the folders up to DEPTH below
it, skipping hidden folders and node_modules), ProgramArguments of the launchd plists (the launchd folder's and
the repo's share/*.plist), zone/zone.mk's text, and every string of the repo's sibling-tool team manifests. A
mention is any bin/, share/, v2/ or zone/ path in them that is a tracked file or folder, wherever it is rooted
(~/devlop/codeteam/bin/x and a worktree's bin/x are both bin/x). Not read: settings.local.json, crontabs, shell
profiles, and other teams' manifests.
"""
import json
import os
import plistlib
import re
from pathlib import Path, PurePosixPath
from xml.parsers.expat import ExpatError

from dan.manifest import reader

DEPTH = 4
MENTION = re.compile(r"(?<![\w.-])(?:bin|share|v2|zone)/[\w.+/-]+")
TEAM_FILES = ("teams/mortar.toml", "teams/tao.toml", "teams/ccjin.toml")


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    items = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [text for item in items for text in _strings(item)]


def _commands(value) -> list[str]:
    if isinstance(value, dict):
        return [text for key, item in value.items()
                for text in ([item] if key == "command" and isinstance(item, str) else _commands(item))]
    return [text for item in value for text in _commands(item)] if isinstance(value, list) else []


def _hook_commands(teams_root: Path) -> list[str]:
    found = []
    for team in sorted(Path(teams_root).glob("team-*")):
        for folder, dirs, _ in os.walk(team):
            depth = len(Path(folder).relative_to(team).parts)
            dirs[:] = sorted(d for d in dirs if depth < DEPTH and not d.startswith(".") and d != "node_modules")
            settings = Path(folder) / ".claude" / "settings.json"
            if settings.is_file():
                found += _commands(json.loads(settings.read_text()))
    return found


def _program_arguments(plists: list[Path]) -> list[str]:
    found = []
    for plist in plists:
        # A LaunchAgents folder holds other programs' plists too; one that does not parse names nothing of ours.
        try:
            found += plistlib.loads(plist.read_bytes()).get("ProgramArguments", [])
        except (plistlib.InvalidFileException, ExpatError, ValueError):
            continue
    return found


def fixed_paths(repo: Path, tracked: set[str], teams_root: Path, launchd_dir: Path) -> set[str]:
    """The tracked files and folders mentioned by the sources above."""
    repo = Path(repo)
    texts = _hook_commands(teams_root)
    plists = sorted(Path(launchd_dir).glob("*.plist")) + [repo / rel for rel in sorted(tracked)
                                                          if PurePosixPath(rel).parent.as_posix() == "share"
                                                          and rel.endswith(".plist")]
    texts += [text for text in _program_arguments(plists) if isinstance(text, str)]
    if "zone/zone.mk" in tracked and (repo / "zone" / "zone.mk").is_file():
        texts.append((repo / "zone" / "zone.mk").read_text())
    for rel in TEAM_FILES:
        if (repo / rel).is_file():
            texts += _strings(reader.loads((repo / rel).read_text()))
    known = tracked | {parent.as_posix() for rel in tracked for parent in PurePosixPath(rel).parents}
    return {path for text in texts for path in (m.rstrip("./") for m in MENTION.findall(text)) if path in known}
