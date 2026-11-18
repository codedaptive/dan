# Over 150 lines: the docstring carries the full output and exit-code contract that the CLI and its tests rely on.
from __future__ import annotations

host: object  # set by bind in this folder's __init__.py; this file reads none of it

import json
import re
from typing import Callable

_Runner = Callable[[list[str]], tuple[int, str, str]]

# One symbol line of `codegraph node --file F --symbols-only`: "- `alpha` (function) (x) -> int — :4".
_SYMBOL = re.compile(r"^- `(?P<name>[^`]+)` \((?P<kind>[^)]+)\).* — :(?P<line>\d+)$")
_NOT_INDEXED = "No indexed file matches"
# codegraph 1.6.2-sm.15 lists at most 200 symbol rows, then this line when there are more (the output cap below can
# cut it away); no CLI option widens the list.
_MORE = re.compile(r"^- … \+(?P<more>\d+) more$")
# The whole line truncateOutput appends when it cuts node's text at its 15000-character cap.
_CUT = "... (output truncated)"


class _Unusable(Exception):  # the index cannot answer in full; the message is the reason after "index unusable at W: "
    pass


# Git says W is outside a work tree, asked first when W has no index or later when checkpoint gave no usable answer:
# `rev-parse --is-inside-work-tree` gave "false", or exited non-zero with "not a git repository" in stderr. Any
# other git failure is _Unusable.
class _OutsideGit(Exception):
    pass


def preflight_lookup(worktree: str, files: list[str], run: _Runner, indexed: bool,
                     seed: Callable[[str, _Runner], str | None] | None) -> tuple[int, str]:
    """Symbols, callers, impact and covering tests of a planned file set, from the codegraph CLI.

    `files` are relative to `worktree`; `run(argv)` returns (returncode, stdout, stderr). `indexed` says whether W
    has .codegraph/codegraph.db. `seed(W, run)` builds W's index and returns None when it did, else the reason it
    did not (any string, empty included); `seed` is None when the team's [land] seed_index switch is off.

    Commands run in this order. When `indexed` is false: first `git -C W rev-parse --is-inside-work-tree`; inside
    git, `seed(W, run)` (when the switch is on); only after a successful seed does the rest follow. When `indexed`
    is true, seed is never called. Then `codegraph checkpoint --json W`; when fresh, `codegraph status --json W`,
    kept only for what checkpoint cannot answer (initialized, a rebuild running, another tree's index, the index
    state); per file `codegraph node -p W --file F --symbols-only`; per symbol `codegraph callers -p W -j -f F S`,
    then `codegraph impact -p W -j -f F S`; once at the end `codegraph affected -p W -j F...`. When checkpoint
    gives no usable answer, `git -C W rev-parse --is-inside-work-tree` runs instead of all the rest. Every command
    here only reads, except the seed: the seed tool writes an index into W, pins the tree, and excludes it from
    Time Machine. A seed never makes a stale index usable: a seeded tree whose checkpoint is not fresh exits 3 like
    any other; checkpoint runs without --fresh and no sync runs.

    Returns (exit code, text). Exit 0, the output:

        preflight-lookup: W
        == F                              one block per planned file, in the order given
          symbol NAME KIND :LINE          one per symbol the file defines, then its callers and impact:
            caller NAME PATH:LINE
            (no callers)                  when it has none
            (callers truncated at N)      when codegraph listed only the first N
            impact NAME PATH:LINE         symbols a change to it reaches, leaving out an entry with the
                                          symbol's own name, path and line (same name elsewhere is shown)
            (no impact)                   when it reaches none
          (no symbols)                    the file is indexed and defines no symbol
          (not in the index)              codegraph does not index the file; no symbol queries run for it
        == tests
          test PATH                       one per test file `codegraph affected` names for the whole set
          (no tests found by codegraph affected)

    The tests block can be empty for bin/ files: codegraph does not index files with no extension, and loading a
    file by path is no import edge (team-codegraph's to fix).

    Exit 2: no files given; the text is "preflight-lookup: no files given", no command runs and seed is not called.
    Exit 3, W outside git (W has no index, or checkpoint gave no usable answer, and git printed "false", or exited
    non-zero with "not a git repository" in stderr; seed is not called): a plain fact, exactly one line, the
    fallback text following on the same line:

        preflight-lookup: no index: W is outside git (R-46); fallback: rg -nw <symbol> in W for each symbol the planned files define; no codegraph result is shown

    Exit 3, index unusable (W has no index and the seed switch is off: "no index, and the team's [land] seed_index
    switch is off"; the seed failed: "codeteam-seed-index: <its reason>"; checkpoint not fresh or files pending,
    or, with git printing "true", exiting other than 0/3 or giving no JSON; git giving any other answer: "git
    rev-parse exited N: <first stderr line>", or "git rev-parse gave no answer" for exit 0 printing neither;
    status: no index, a rebuild running, another tree's index, state not complete; a later command exiting
    non-zero or giving no JSON; a codegraph answer cut short: node's "- … +N more" line (any N) gives "incomplete:
    codegraph node cut the symbol list of F short (K shown, +N more)", else node's "... (output truncated)" line
    gives "incomplete: codegraph node cut the symbol list of F short (K shown, output truncated)", and impact's
    "truncated": true gives "incomplete: codegraph impact cut the impact of S in F short (truncated: true)"): no
    partial result is shown; the text is exactly two lines:

        preflight-lookup: index unusable at W: REASON
        fallback: rg -nw <symbol> in W for each symbol the planned files define; no codegraph result is shown
    """
    if not files:
        return 2, "preflight-lookup: no files given\n"
    fallback = (f"fallback: rg -nw <symbol> in {worktree} for each symbol the planned files define; "
                "no codegraph result is shown\n")
    try:
        if not indexed:
            _check_git(worktree, run)
            if seed is None:
                raise _Unusable("no index, and the team's [land] seed_index switch is off")
            if (reason := seed(worktree, run)) is not None:
                raise _Unusable(f"codeteam-seed-index: {reason}")
        _check_checkpoint(worktree, run)
        _check_status(worktree, run)
        lines = [f"preflight-lookup: {worktree}"]
        for path in files:
            lines += _file_block(worktree, path, run)
        lines += _tests_block(worktree, files, run)
    except _OutsideGit:
        return 3, f"preflight-lookup: no index: {worktree} is outside git (R-46); {fallback}"
    except _Unusable as reason:
        return 3, f"preflight-lookup: index unusable at {worktree}: {reason}\n{fallback}"
    return 0, "".join(f"{line}\n" for line in lines)


def _output(argv: list[str], run: _Runner) -> str:
    rc, out, err = run(argv)
    if rc != 0:
        first = err.splitlines()[0] if err else ""
        raise _Unusable(f"codegraph {argv[1]} exited {rc}: {first}")
    return out


def _json(argv: list[str], run: _Runner) -> dict:
    out = _output(argv, run)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        raise _Unusable(f"codegraph {argv[1]} gave no JSON") from None


def _check_checkpoint(worktree: str, run: _Runner) -> None:
    # Checkpoint exits 0 when fresh and 3 when not, with JSON either way; any other answer is no answer.
    rc, out, err = run(["codegraph", "checkpoint", "--json", worktree])
    try:
        checkpoint = json.loads(out) if rc in (0, 3) else None
    except json.JSONDecodeError:
        checkpoint = None
    if checkpoint is None:
        _check_git(worktree, run)
        raise _Unusable("codegraph checkpoint gave no JSON" if rc in (0, 3)
                        else f"codegraph checkpoint exited {rc}: {err.splitlines()[0] if err else ''}")
    pending = checkpoint.get("pending") or 0
    if pending > 0 or not checkpoint.get("fresh"):
        raise _Unusable(f"not fresh: {pending} files pending" if pending > 0 else "not fresh")


def _check_git(worktree: str, run: _Runner) -> None:
    # Returns only when git says W is inside a work tree. Real git outside one: exit 128, "fatal: not a git
    # repository (or any of the parent directories): .git"; other 128s (dubious ownership) are no answer.
    rc, out, err = run(["git", "-C", worktree, "rev-parse", "--is-inside-work-tree"])
    if (rc == 0 and out.strip() == "false") or (rc != 0 and "not a git repository" in err):
        raise _OutsideGit
    if rc != 0:
        raise _Unusable(f"git rev-parse exited {rc}: {err.splitlines()[0] if err else ''}")
    if out.strip() != "true":
        raise _Unusable("git rev-parse gave no answer")


def _check_status(worktree: str, run: _Runner) -> None:
    status = _json(["codegraph", "status", "--json", worktree], run)
    state, other = (status.get("index") or {}).get("state"), status.get("worktreeMismatch")
    for bad, reason in ((not status.get("initialized"), "no index"),
                        (status.get("rebuildInProgress"), "a rebuild is running"),
                        (other, f"index belongs to another tree: {other}"),
                        (state != "complete", f"index state {state}")):
        if bad:
            raise _Unusable(reason)


def _file_block(worktree: str, path: str, run: _Runner) -> list[str]:
    out = _output(["codegraph", "node", "-p", worktree, "--file", path, "--symbols-only"], run)
    if out.startswith(_NOT_INDEXED):
        return [f"== {path}", "  (not in the index)"]
    rows = out.splitlines()
    symbols = [m for m in map(_SYMBOL.match, rows) if m]
    more = next(filter(None, map(_MORE.match, rows)), None)
    if more or _CUT in rows:
        raise _Unusable(f"incomplete: codegraph node cut the symbol list of {path} short ({len(symbols)} shown, "
                        + (f"+{more['more']} more)" if more else "output truncated)"))
    if not symbols:
        return [f"== {path}", "  (no symbols)"]
    lines = [f"== {path}"]
    for m in symbols:
        lines.append(f"  symbol {m['name']} {m['kind']} :{m['line']}")
        lines += _callers(worktree, path, m["name"], run)
        lines += _impact(worktree, path, m["name"], run)
    return lines


def _callers(worktree: str, path: str, name: str, run: _Runner) -> list[str]:
    found = _json(["codegraph", "callers", "-p", worktree, "-j", "-f", path, name], run)
    lines = [f"    caller {c['name']} {c['filePath']}:{c['startLine']}" for c in found.get("callers", [])]
    if found.get("truncated"):
        lines.append(f"    (callers truncated at {found.get('limit')})")
    return lines or ["    (no callers)"]


def _impact(worktree: str, path: str, name: str, run: _Runner) -> list[str]:
    found = _json(["codegraph", "impact", "-p", worktree, "-j", "-f", path, name], run)
    if found.get("truncated"):
        raise _Unusable(f"incomplete: codegraph impact cut the impact of {name} in {path} short (truncated: true)")
    # Affected entries carry no id, so the target itself is recognised by name, file and line.
    targets = {(t["name"], t["filePath"], t["startLine"]) for t in found.get("targets", [])}
    lines = [f"    impact {a['name']} {a['filePath']}:{a['startLine']}"
             for a in found.get("affected", []) if (a["name"], a["filePath"], a["startLine"]) not in targets]
    return lines or ["    (no impact)"]


def _tests_block(worktree: str, files: list[str], run: _Runner) -> list[str]:
    found = _json(["codegraph", "affected", "-p", worktree, "-j", *files], run)
    return ["== tests", *([f"  test {p}" for p in found.get("affectedTests", [])]
                          or ["  (no tests found by codegraph affected)"])]
