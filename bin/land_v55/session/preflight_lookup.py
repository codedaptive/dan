from __future__ import annotations

host: object  # set by bind in this folder's __init__.py; this file reads none of it

import importlib.util
from pathlib import Path
from typing import Callable

_Runner = Callable[[list[str]], tuple[int, str, str]]

# The private helpers, one per file in preflight_lookup/ beside this file, loaded in this order: each file is run as
# a fresh module holding _Runner and the helpers loaded before it, and names them as its own globals.
_HELPERS = ("_Unusable", "_OutsideGit", "_output", "_json", "_check_git", "_check_checkpoint", "_check_status",
            "_file_block", "_tests_block")


def _load_helpers() -> dict:
    """{name: helper} for _HELPERS, with _Runner."""
    helpers = {"_Runner": _Runner}
    folder = Path(__file__).resolve().parent / "preflight_lookup"
    for name in _HELPERS:
        spec = importlib.util.spec_from_file_location(f"preflight_lookup.{name}", folder / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        vars(module).update(helpers)
        spec.loader.exec_module(module)
        helpers[name] = getattr(module, name)
    return helpers


globals().update(_load_helpers())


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
    Time Machine. A seed never makes a stale index usable: a seeded tree whose checkpoint is not fresh returns 3 like
    any other; checkpoint runs without --fresh and no sync runs.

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
