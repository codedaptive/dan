from __future__ import annotations

import re
from pathlib import Path

from dan.manifest import reader
from dan.model.errors import TextError
from dan.ports.session import CheckPorts
from dan.runtime.check_team.setup import (
    git,
    say,
)

# The fleet tools' installed versions against each tool's newest release tag, machine-wide (not per team).
#
# The tools are those each `teams/*.toml` in the checkout this command runs from names under its `tools` key, and each
# tool's repo is that manifest's `repo`. A tool more than one manifest names is reported and not checked. It reports
# and never refuses (forge-design/27-PLAN-tools-in-use-2026-11-22.md §8 item 7): INFO or PASS lines only, never FIX, so
# it never changes the exit code. A version the tool does not print, or a repo with no release tag, reads "unknown".
# It writes nothing and runs nothing but `<tool> --version` and `git tag --list`.


VERSION = re.compile(r"\d+\.\d+\.\d+")
RELEASE_TAG = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def _installed(ports: CheckPorts, path: str) -> str | None:
    try:
        out = ports.proc.capture([path, '--version'])
    except OSError:
        return None
    found = VERSION.search(out.stdout) or VERSION.search(out.stderr)
    return found and found.group()


def _newest_tag(ports: CheckPorts, repo) -> tuple[tuple[int, ...], str] | None:
    releases = [(tuple(map(int, m.groups())), tag) for tag in git(ports, repo, "tag", "--list").splitlines()
                if (m := RELEASE_TAG.match(tag))]
    return max(releases, default=None)


def _report(ports: CheckPorts, cmd: str, repo) -> None:

    path, places = ports.find_tool(cmd)
    if path is None:
        return say(ports, None, f"{cmd} not installed (not on {places[0]} nor in {places[1]})")
    installed = _installed(ports, path)
    newest = _newest_tag(ports, repo)
    if installed is None:
        return say(ports, None, f"{cmd} installed unknown, newest {newest[1] if newest else 'release unknown'}")
    if newest is None:
        return say(ports, None, f"{cmd} {installed}, newest release unknown")
    numbers, tag = newest
    if tuple(map(int, installed.split("."))) < numbers:
        return say(ports, None, f"{cmd} {installed} is behind {tag}")
    say(ports, True, f"{cmd} {installed} is current ({tag})")


def _named_tools(ports: CheckPorts) -> dict[str, list[tuple[str, str]]]:
    """Each tool name to the (manifest name, repo) pairs that name it, saying why any manifest is skipped."""
    named: dict[str, list[tuple[str, str]]] = {}
    for mpath in sorted(ports.files.glob(ports.root / 'teams', '*.toml'), key=lambda p: p.name):
        name = mpath.stem
        try:
            manifest = reader.loads(ports.files.read_text(mpath))
        except (OSError, TextError, UnicodeDecodeError, reader.TOMLDecodeError) as error:
            say(ports, None, f"teams/{name}.toml unreadable: {error}")
            continue
        if "tools" not in manifest:
            continue
        tools, repo = manifest["tools"], manifest.get("repo")
        if not isinstance(tools, list) or not all(isinstance(tool, str) for tool in tools):
            say(ports, None, f"teams/{name}.toml: tools is not a list of tool names")
        elif not isinstance(repo, str):
            say(ports, None, f"teams/{name}.toml: names tools but no repo")
        else:
            for tool in tools:
                named.setdefault(tool, []).append((name, repo))
    return named


def tool_versions(ports: CheckPorts) -> None:
    print("== tools", file=ports.stdout())
    for tool, owners in sorted(_named_tools(ports).items()):
        if len(owners) > 1:
            files = ", ".join(sorted(f"{name}.toml" for name, _ in owners))
            say(ports, None, f"{tool} named by more than one manifest ({files}); not checked")
        else:
            _report(ports, tool, ports.expand(Path(owners[0][1])))
