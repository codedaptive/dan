from __future__ import annotations

import json
import re
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from typing import Callable

_Runner = Callable[[list[str]], tuple[int, str, str]]


class _Unusable(Exception):  # the index cannot answer in full; the message is the reason after "index unusable at W: "
    pass


# Git says W is outside a work tree, asked first when W has no index or later when checkpoint gave no usable answer:
# `rev-parse --is-inside-work-tree` gave "false", or exited non-zero with "not a git repository" in stderr. Any
# other git failure is _Unusable.
class _OutsideGit(Exception):
    pass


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


def _check_checkpoint(worktree: str, run: _Runner) -> None:
    # Checkpoint exits 0 when fresh and 3 when not, with JSON either way; any other answer is no answer.
    rc, out, err = run(["codegraph", "checkpoint", "--json", worktree])
    try:
        checkpoint = json.loads(out) if rc in (0, 3) else None
    except json.JSONDecodeError:
        checkpoint = None
    if checkpoint is None:
        _check_git(worktree, run)
        raise _Unusable(
            "codegraph checkpoint gave no JSON"
            if rc in (0, 3)
            else f"codegraph checkpoint exited {rc}: {err.splitlines()[0] if err else ''}"
        )
    pending = checkpoint.get("pending") or 0
    if pending > 0 or not checkpoint.get("fresh"):
        raise _Unusable(f"not fresh: {pending} files pending" if pending > 0 else "not fresh")


def _check_status(worktree: str, run: _Runner) -> None:
    status = _json(["codegraph", "status", "--json", worktree], run)
    state, other = (status.get("index") or {}).get("state"), status.get("worktreeMismatch")
    for bad, reason in (
        (not status.get("initialized"), "no index"),
        (status.get("rebuildInProgress"), "a rebuild is running"),
        (other, f"index belongs to another tree: {other}"),
        (state != "complete", f"index state {state}"),
    ):
        if bad:
            raise _Unusable(reason)


# One symbol line of `codegraph node --file F --symbols-only`: "- `alpha` (function) (x) -> int — :4".
_SYMBOL = re.compile(r"^- `(?P<name>[^`]+)` \((?P<kind>[^)]+)\).* — :(?P<line>\d+)$")
_NOT_INDEXED = "No indexed file matches"
# codegraph 1.6.3-sm.18 lists at most 200 symbol rows, then this line when there are more (the output cap below can
# cut it away); no CLI option widens the list.
_MORE = re.compile(r"^- … \+(?P<more>\d+) more$")
# The whole line truncateOutput appends when it cuts node's text at its 15000-character cap.
_CUT = "... (output truncated)"


def _file_block(worktree: str, path: str, run: _Runner) -> tuple[list[str], list[str]]:
    """(lines, names) from F's `codegraph node`: one "  symbol" line per name, in node's order, each to be followed
    by that symbol's callers and impact; or, with no names, the one note line that ends F's block."""
    out = _output(["codegraph", "node", "-p", worktree, "--file", path, "--symbols-only"], run)
    if out.startswith(_NOT_INDEXED):
        return ["  (not in the index)"], []
    rows = out.splitlines()
    symbols = [m for m in map(_SYMBOL.match, rows) if m]
    more = next(filter(None, map(_MORE.match, rows)), None)
    if more or _CUT in rows:
        raise _Unusable(
            f"incomplete: codegraph node cut the symbol list of {path} short ({len(symbols)} shown, "
            + (f"+{more['more']} more)" if more else "output truncated)")
        )
    if not symbols:
        return ["  (no symbols)"], []
    return [f"  symbol {m['name']} {m['kind']} :{m['line']}" for m in symbols], [m["name"] for m in symbols]


def _file_blocks(worktree: str, files: list[str], run: _Runner, workers: int, progress) -> list[str]:
    """The "== F" blocks of `files`, in the order given: every file's node query, then every symbol's callers and
    impact, on one pool of at most `workers` calls at once. The answers are composed in sequential order, so the
    _Unusable raised is the first one a one-by-one run would have met, and no block is returned beside it."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        nodes, symbols = _collect(pool, worktree, files, run, progress)
    lines = []
    for i, path in enumerate(files):
        notes, names = nodes[i].result()
        lines.append(f"== {path}")
        if not names:
            lines += notes
            continue
        for note, symbol in zip(notes, symbols[i]):
            lines.append(note)
            lines += symbol.result()
    return lines


def _collect(
    pool: ThreadPoolExecutor, worktree: str, files: list[str], run: _Runner, progress
) -> tuple[list[Future], dict[int, list[Future]]]:
    """Run the queries and wait for them all, printing each file's progress line to stderr as it finishes. A file
    placed after an unusable node in the order given gets no symbol queries if its node answers once that unusable
    node is known: its block can never be shown."""

    nodes = [pool.submit(_file_block, worktree, path, run) for path in files]
    pending = {node: (i, True) for i, node in enumerate(nodes)}
    symbols: dict[int, list[Future]] = {}
    left = [0] * len(files)
    first_bad = len(files)
    finished = 0
    while pending:
        done, _ = wait(pending, return_when=FIRST_COMPLETED)
        for future in done:
            i, is_node = pending.pop(future)
            if not is_node:
                left[i] -= 1
            elif future.exception() is not None:
                first_bad = min(first_bad, i)
            elif i < first_bad and (names := future.result()[1]):
                symbols[i] = [pool.submit(_symbol_block, worktree, files[i], name, run) for name in names]
                pending.update(dict.fromkeys(symbols[i], (i, False)))
                left[i] = len(names)
            if not left[i]:
                finished += 1
                if progress is not None:
                    print(f"preflight-lookup: {files[i]} ({finished}/{len(files)})", file=progress(), flush=True)
    return nodes, symbols


def _symbol_block(worktree: str, path: str, name: str, run: _Runner) -> list[str]:
    return _callers(worktree, path, name, run) + _impact(worktree, path, name, run)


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
    lines = [
        f"    impact {a['name']} {a['filePath']}:{a['startLine']}"
        for a in found.get("affected", [])
        if (a["name"], a["filePath"], a["startLine"]) not in targets
    ]
    return lines or ["    (no impact)"]


def _tests_block(worktree: str, files: list[str], run: _Runner) -> list[str]:
    found = _json(["codegraph", "affected", "-p", worktree, "-j", *files], run)
    return [
        "== tests",
        *([f"  test {p}" for p in found.get("affectedTests", [])] or ["  (no tests found by codegraph affected)"]),
    ]


# How many per-file and per-symbol codegraph calls run at once. One CLI call costs about 2 s wall but about 0.4 s
# CPU, nearly all of it process start (`codegraph --version` costs the same), so the lookup waits on latency, not
# CPU. node, callers and impact open the index read-only (SQLite WAL), and 16 parallel calls gave answers identical
# to sequential ones on a real index. At about 0.4 s CPU per 2 s call, 16 stays under the machine's 18 cores.
_WORKERS = 16


def preflight_lookup(worktree: str, files: list[str], run: _Runner, indexed: bool, *, progress=None) -> tuple[int, str]:
    """Symbols, callers, impact and covering tests of a planned file set, from the codegraph CLI.

    `files` are relative to `worktree`; `run(argv)` returns (returncode, stdout, stderr). `indexed` says whether W
    has .codegraph/codegraph.db.

    Commands run in this order. When `indexed` is false, only `git -C W rev-parse --is-inside-work-tree` runs: outside
    git it returns the outside-git 3, inside git the "no index" 3. When `indexed` is true, first
    `codegraph checkpoint --json W`; when fresh, `codegraph status --json W`,
    kept only for what checkpoint cannot answer (initialized, a rebuild running, another tree's index, the index
    state). These preliminary commands run first, one at a time. Then the per-file and per-symbol queries run on a
    pool of at most _WORKERS at once: every file's `codegraph node -p W --file F --symbols-only` first, then per
    symbol `codegraph callers -p W -j -f F S` and `codegraph impact -p W -j -f F S`; their answers are composed in
    the order a one-by-one run gives (files as given, node's symbols, callers then impact), so when several are
    unusable the reason is the first in that order. Last, on the calling thread, `codegraph affected -p W -j F...`.
    As each file's node, callers and impact answers are all in (a file not in the index, with no symbols or with an
    unusable node: at its node answer; so is a file after an unusable one in the order given whose node answers once
    that unusable node is known, else it gets its symbol queries), one line goes to stderr,
    `preflight-lookup: F (i/N)`, i counting the files finished so far and N the files given; no such line is printed
    when no per-file query runs. When checkpoint gives no usable answer, `git -C W rev-parse --is-inside-work-tree`
    runs instead of all the rest. Every command here only reads: checkpoint runs without --fresh and no sync runs, so
    a stale index returns 3.

    Returns (code, text). The codes are this function's return, not the command's exit: preflight_lookup_cli turns a 3
    into exit 0 once the plan is recorded. Exit 0, the output:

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

    Exit 2: no files given; the text is "preflight-lookup: no files given" and no command runs.
    Exit 3, W outside git (W has no index, or checkpoint gave no usable answer, and git printed "false", or exited
    non-zero with "not a git repository" in stderr): a plain fact, exactly one line, the
    fallback text following on the same line:

        preflight-lookup: no index: W is outside git (R-46); fallback: rg -nw <symbol> in W for each symbol the planned files define; no codegraph result is shown

    Exit 3, index unusable (W has no index and git printed "true": "no index"; checkpoint not fresh or files pending,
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
    fallback = (
        f"fallback: rg -nw <symbol> in {worktree} for each symbol the planned files define; "
        "no codegraph result is shown\n"
    )
    try:
        if not indexed:
            _check_git(worktree, run)
            raise _Unusable("no index")
        _check_checkpoint(worktree, run)
        _check_status(worktree, run)
        lines = [f"preflight-lookup: {worktree}"]
        lines += _file_blocks(worktree, files, run, _WORKERS, progress)
        lines += _tests_block(worktree, files, run)
    except _OutsideGit:
        return 3, f"preflight-lookup: no index: {worktree} is outside git (R-46); {fallback}"
    except _Unusable as reason:
        return 3, f"preflight-lookup: index unusable at {worktree}: {reason}\n{fallback}"
    return 0, "".join(f"{line}\n" for line in lines)
