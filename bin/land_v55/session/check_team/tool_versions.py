"""The fleet tools' installed versions against each tool's newest release tag, machine-wide (not per team).

The tools are those each `teams/*.toml` in the checkout this command runs from names under its `tools` key, and each
tool's repo is that manifest's `repo`. A tool more than one manifest names is reported and not checked. It reports
and never refuses (forge-design/27-PLAN-tools-in-use-2026-11-22.md §8 item 7): INFO or PASS lines only, never FIX, so
it never changes the exit code. A version the tool does not print, or a repo with no release tag, reads "unknown".
It writes nothing and runs nothing but `<tool> --version` and `git tag --list`.
"""
import re
import subprocess

host: object  # set by bin/codeteam-check-team before this file runs: its globals, read at call time

VERSION = re.compile(r"\d+\.\d+\.\d+")
RELEASE_TAG = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def _installed(path: str) -> str | None:
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True)
    except OSError:
        return None
    found = VERSION.search(out.stdout) or VERSION.search(out.stderr)
    return found and found.group()


def _newest_tag(repo) -> tuple[tuple[int, ...], str] | None:
    releases = [(tuple(map(int, m.groups())), tag) for tag in host.git(repo, "tag", "--list").splitlines()
                if (m := RELEASE_TAG.match(tag))]
    return max(releases, default=None)


def _report(cmd: str, repo) -> None:
    share = host._SESSION.parents[2] / "share"
    if str(share) not in host.sys.path:
        host.sys.path.insert(0, str(share))
    from codeteam_find_tool import find_tool
    path, places = find_tool(cmd)
    if path is None:
        return host.say(None, f"{cmd} not installed (not on {places[0]} nor in {places[1]})")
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


def _named_tools() -> dict[str, list[tuple[str, str]]]:
    """Each tool name to the (manifest name, repo) pairs that name it, saying why any manifest is skipped."""
    named: dict[str, list[tuple[str, str]]] = {}
    # _SESSION is <checkout>/bin/land_v55/session, so the manifests are those of the checkout the tool runs from.
    for mpath in sorted((host._SESSION.parents[2] / "teams").glob("*.toml"), key=lambda p: p.name):
        name = mpath.stem
        try:
            manifest = host.tomllib.loads(mpath.read_text())
        except (OSError, UnicodeDecodeError, host.tomllib.TOMLDecodeError) as error:
            host.say(None, f"teams/{name}.toml unreadable: {error}")
            continue
        if "tools" not in manifest:
            continue
        tools, repo = manifest["tools"], manifest.get("repo")
        if not isinstance(tools, list) or not all(isinstance(tool, str) for tool in tools):
            host.say(None, f"teams/{name}.toml: tools is not a list of tool names")
        elif not isinstance(repo, str):
            host.say(None, f"teams/{name}.toml: names tools but no repo")
        else:
            for tool in tools:
                named.setdefault(tool, []).append((name, repo))
    return named


def tool_versions() -> None:
    print("== tools")
    for tool, owners in sorted(_named_tools().items()):
        if len(owners) > 1:
            files = ", ".join(sorted(f"{name}.toml" for name, _ in owners))
            host.say(None, f"{tool} named by more than one manifest ({files}); not checked")
        else:
            _report(tool, host.Path(owners[0][1]).expanduser())
