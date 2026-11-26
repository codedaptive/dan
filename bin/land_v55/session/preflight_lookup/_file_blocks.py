from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_Unusable: type[Exception]
_json: object
_file_block: object


def _file_blocks(worktree: str, files: list[str], run: _Runner, workers: int) -> list[str]:
    """The "== F" blocks of `files`, in the order given: every file's node query, then every symbol's callers and
    impact, on one pool of at most `workers` calls at once. The answers are composed in sequential order, so the
    _Unusable raised is the first one a one-by-one run would have met, and no block is returned beside it."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        nodes, symbols = _collect(pool, worktree, files, run)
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


def _collect(pool: ThreadPoolExecutor, worktree: str, files: list[str],
             run: _Runner) -> tuple[list[Future], dict[int, list[Future]]]:
    """Run the queries and wait for them all, printing each file's progress line to stderr as it finishes. A file
    placed after an unusable node in the order given gets no symbol queries if its node answers once that unusable
    node is known: its block can never be shown."""
    import sys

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
                print(f"preflight-lookup: {files[i]} ({finished}/{len(files)})", file=sys.stderr, flush=True)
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
    lines = [f"    impact {a['name']} {a['filePath']}:{a['startLine']}"
             for a in found.get("affected", []) if (a["name"], a["filePath"], a["startLine"]) not in targets]
    return lines or ["    (no impact)"]
