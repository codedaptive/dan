"""The fleet tools' installed versions against each tool's newest release tag, machine-wide (not per team).

Each tool's repo comes from its team manifest, `teams/<team>.toml` in the checkout this command runs from. It reports
and never refuses (forge-design/27-PLAN-tools-in-use-2026-11-22.md §8 item 7): INFO or PASS lines only, never FIX, so
it never changes the exit code. A version the tool does not print, or a repo with no release tag, reads "unknown".
It writes nothing and runs nothing but `<tool> --version` and `git tag --list`.
"""
import re
import shutil
import subprocess

host: object  # set by bin/codeteam-check-team before this file runs: its globals, read at call time

TOOLS = (("ts", "tessera"), ("tm", "temperare"), ("mr", "mortar"), ("tn", "tensile"))
VERSION = re.compile(r"\d+\.\d+\.\d+")
RELEASE_TAG = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def _installed(path: str) -> str | None:
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    found = VERSION.search(out.stdout) or VERSION.search(out.stderr)
    return found and found.group()


def _newest_tag(repo) -> tuple[tuple[int, ...], str] | None:
    releases = [(tuple(map(int, m.groups())), tag) for tag in host.git(repo, "tag", "--list").splitlines()
                if (m := RELEASE_TAG.match(tag))]
    return max(releases, default=None)


def _report(cmd: str, team: str) -> None:
    # _SESSION is <checkout>/bin/land_v55/session, so the manifests are those of the checkout the tool runs from.
    mpath = host._SESSION.parents[2] / "teams" / f"{team}.toml"
    if not mpath.exists():
        return host.say(None, f"{cmd}: no manifest {mpath}")
    repo = host.Path(host.tomllib.loads(mpath.read_text())["repo"]).expanduser()
    local_bin = host.os.path.expanduser("~/.local/bin")
    # With no home known, expanduser leaves "~/.local/bin" relative, and which() would search that folder under the cwd.
    path = shutil.which(cmd) or (shutil.which(cmd, path=local_bin) if host.os.path.isabs(local_bin) else None)
    if path is None:
        return host.say(None, f"{cmd} not installed (not on PATH nor in {local_bin})")
    installed = _installed(path)
    newest = _newest_tag(repo)
    if installed is None:
        return host.say(None, f"{cmd} installed unknown, newest {newest[1] if newest else 'release unknown'}")
    if newest is None:
        return host.say(None, f"{cmd} {installed}, newest release unknown")
    numbers, tag = newest
    if tuple(map(int, installed.split("."))) < numbers:
        return host.say(None, f"{cmd} {installed} is behind {tag}")
    host.say(True, f"{cmd} {installed} is current ({tag})")


def tool_versions() -> None:
    print("== tools")
    for cmd, team in TOOLS:
        _report(cmd, team)
