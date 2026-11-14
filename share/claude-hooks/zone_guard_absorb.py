"""The zone guard's rule for `jj absorb` in a v5.5 request folder (S-21).

A request folder (`<team>/wo/<lane>/<name>` with a `.jj` directory) absorbs only into its own
commits: `jj absorb --into '<zone bookmark>..@'`, the bookmark read from the folder's record at
`<team>/land/wo/<name>.json` (written by bin/land_v55/wo_cut_folder.py; read here, never written).
Absorb in a folder that is neither a request folder nor below one, in a git-only request folder,
or with `-h`/`--help` is not judged by this rule. A judged absorb whose record is good is refused
when it carries `--config` or `--config-file`, since a revset alias set that way can change what
`<bookmark>..@` means.

The --into values are read the way jj 0.47.1 parses them: `--into V`, `--into=V`, `--to` (its
alias) and `-t` alone or inside a short cluster (`-it V`, `-itV`, `-it=V`; `-t=` gives the empty
value). The values of other options (`-f`/`--from`, `--tool`, `-R`, jj's global options) and the
words after `--` are not --into values. Pure stdlib; a bad record is refused here rather than raised, because the guard
lets a command through on its own exceptions.
"""
import json
import os
import re
from pathlib import Path

_BOOKMARK = re.compile(r"[A-Za-z0-9._/-]+")
_INTO = ("--into", "--to")
_OTHER_VALUED = {"--from", "--tool", "--repository"}
_CONFIG = ("--config", "--config-file")
_SHORT_VALUED = "tfR"   # in a short cluster these take the rest of the word, or the next word


def _request_root(folder: str, team_root: str, lane: str) -> Path | None:
    """The request folder `folder` equals or is below, or None outside `<team>/wo/<lane>/`."""
    base = Path(os.path.realpath(team_root)) / "wo" / lane
    try:
        rel = Path(folder).relative_to(base)
    except ValueError:
        return None
    return base / rel.parts[0] if rel.parts else None


def _short_cluster(word: str, nxt: str | None) -> tuple[list[str], bool, int]:
    """(--into values, help seen, words consumed) for a cluster such as `-it=V`."""
    for k, letter in enumerate(word[1:], start=1):
        if letter == "h":
            return [], True, 1
        if letter in _SHORT_VALUED:
            rest = word[k + 1:]
            value, used = (rest.removeprefix("="), 1) if rest else (nxt, 2)
            return ([value] if letter == "t" and value is not None else []), False, used
    return [], False, 1


def _long_option(word: str, nxt: str | None, value_options: set[str]) -> tuple[list[str], bool, int]:
    """(--into values, help seen, words consumed) for a `--name` or `--name=value` word."""
    name, eq, value = word.partition("=")
    if word == "--help":
        return [], True, 1
    if name in _INTO:
        if eq:
            return [value], False, 1
        return ([nxt] if nxt is not None else []), False, 2
    if not eq and (name in value_options or name in _OTHER_VALUED):
        return [], False, 2
    return [], False, 1


def _scan(args: list[str], value_options: set[str]) -> tuple[list[str], bool, bool]:
    """(the --into values, whether help was asked for, whether a --config option was given)
    among the option words before `--`."""
    intos, i, configured = [], 0, False
    while i < len(args):
        word, nxt = args[i], args[i + 1] if i + 1 < len(args) else None
        if word == "--":
            break
        if word.startswith("--"):
            configured = configured or word.partition("=")[0] in _CONFIG
            found, helped, used = _long_option(word, nxt, value_options)
        elif word.startswith("-") and len(word) > 1:
            found, helped, used = _short_cluster(word, nxt)
        else:
            found, helped, used = [], False, 1
        if helped:
            return intos, True, configured
        intos += found
        i += used
    return intos, False, configured


def _read_record(record: Path, root: Path) -> tuple[str | None, str | None]:
    """(the bookmark, None) from a good record, else (None, what is wrong with it)."""
    try:
        data = json.loads(record.read_text())
    except OSError as e:
        return None, f"it cannot be read ({e.strerror or e})"
    except ValueError:
        return None, "it is not JSON"
    if not isinstance(data, dict):
        return None, "it is not a JSON object"
    if "workspace" not in data:
        return None, "it has no `workspace`"
    bookmark, tree = data.get("bookmark"), data.get("tree")
    # A trailing `-` or a `..` would make `<bookmark>..@` a different revset (`zone/x-..@`).
    if (not isinstance(bookmark, str) or not _BOOKMARK.fullmatch(bookmark)
            or bookmark.startswith("-") or bookmark.endswith("-") or ".." in bookmark):
        return None, f"its `bookmark` ({bookmark!r}) is not a bookmark name"
    if not isinstance(tree, str) or Path(os.path.realpath(tree)) != root:
        return None, f"its `tree` ({tree!r}) is not this folder"
    return bookmark, None


def _given(intos: list[str]) -> str:
    if not intos:
        return "it was given no --into"
    if len(intos) > 1:
        return f"it was given {len(intos)} --into values"
    return f"it was given --into `{intos[0]}`"


def absorb_refusal(args: list[str], folder: str, team_root: str, lane: str,
                   value_options: set[str]) -> str | None:
    """The refusal text for `jj <args>` (an absorb) run in `folder`, or None when it is allowed
    or not judged. `folder` is a realpath; `value_options` are jj's global options that take a
    value."""
    root = _request_root(folder, team_root, lane)
    if root is None or not (root / ".jj").is_dir():
        return None
    intos, helped, configured = _scan(args, value_options)
    if helped:
        return None
    record = Path(team_root) / "land" / "wo" / f"{root.name}.json"
    bookmark, problem = _read_record(record, root)
    if problem:
        return (f"jj absorb in request folder `{root}` is refused until its record `{record}` names its "
                f"zone bookmark (S-21): {problem}")
    want = f"{bookmark}..@"
    if configured:
        return (f"jj absorb in request folder `{root}` is refused with --config or --config-file, which can "
                f"change what `{want}` means: run it without them, `jj absorb --into '{want}'` (S-21)")
    if intos == [want]:
        return None
    return (f"jj absorb in request folder `{root}` absorbs only into this request's own commits: run "
            f"`jj absorb --into '{want}'` (S-21); {_given(intos)}")
