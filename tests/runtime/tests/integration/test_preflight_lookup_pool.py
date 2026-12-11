import json
import re
import subprocess
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", [
    "large-output-progress-and-concurrency", "truncated-impact", "first-unusable",
    "no-files", "unusable-preliminary",
])
def test_preflight_lookup_pool(case, tmp_path, capsys, load_session_module, fake_preflight_codegraph):
    worktree = str(tmp_path / "tree")
    lookup = load_session_module("preflight_lookup", SimpleNamespace())
    # Two full rounds of node calls and one more keep the pool at its cap with work queued behind it, and reach
    # i = 17 for a second unindexed file; every fake call is a real process, so more files cost time and prove nothing.
    count = 60 if case in ("truncated-impact", "first-unusable") else 2 * lookup._WORKERS + 1
    files = [f"src/file_{i:03}.py" for i in range(count)]
    answers = {}
    expected = [f"preflight-lookup: {worktree}"]

    def answer(args, value, code=0, error=""):
        answers[json.dumps(args)] = [code, value, error]

    answer(["checkpoint", "--json", worktree], json.dumps({"fresh": True, "pending": 0}))
    answer(["status", "--json", worktree], json.dumps({"initialized": True, "index": {"state": "complete"}}))
    answer(["affected", "-p", worktree, "-j", *files], json.dumps({
        "affectedTests": ["tests/test_first.py", "tests/test_second.py"],
    }))
    for i, path in enumerate(files):
        node = ["node", "-p", worktree, "--file", path, "--symbols-only"]
        expected.append(f"== {path}")
        if i % 17 == 0:
            answer(node, f'No indexed file matches "{path}".\n')
            expected.append("  (not in the index)")
            continue
        symbols = [f"sym_{i}_{n}" for n in range(i % 5)]
        answer(node, f"**{path}** — {len(symbols)} symbols\n\n**Symbols**\n" + "".join(
            f"- `{name}` (function) () — :{n + 1}\n" for n, name in enumerate(symbols)
        ))
        if not symbols:
            expected.append("  (no symbols)")
        for n, name in enumerate(symbols):
            answer(["callers", "-p", worktree, "-j", "-f", path, name], json.dumps({
                "callers": [{"name": f"use_{name}", "filePath": "src/use.py", "startLine": n + 10}],
            }))
            answer(["impact", "-p", worktree, "-j", "-f", path, name], json.dumps({
                "affected": [{"name": f"reach_{name}", "filePath": "src/reach.py", "startLine": n + 20}],
            }))
            expected.extend((f"  symbol {name} function :{n + 1}",
                             f"    caller use_{name} src/use.py:{n + 10}",
                             f"    impact reach_{name} src/reach.py:{n + 20}"))
    expected.extend(("== tests", "  test tests/test_first.py", "  test tests/test_second.py"))

    if case in ("truncated-impact", "first-unusable"):
        answer(["impact", "-p", worktree, "-j", "-f", files[22], "sym_22_0"],
               json.dumps({"affected": [], "truncated": True}))
    if case == "first-unusable":
        answer(["node", "-p", worktree, "--file", files[41], "--symbols-only"], "", 7, "node broke\n")
    if case == "unusable-preliminary":
        answer(["checkpoint", "--json", worktree], json.dumps({"fresh": False, "pending": 0}))

    state = fake_preflight_codegraph(answers)
    runner = load_session_module("codegraph_run", SimpleNamespace(subprocess=subprocess))
    code, text = lookup.preflight_lookup(worktree, [] if case == "no-files" else files,
                                         runner.codegraph_run, True, None)
    captured = capsys.readouterr()
    assert captured.out == ""

    if case == "large-output-progress-and-concurrency":
        assert (code, text) == (0, "\n".join(expected) + "\n")
        active, peak = map(int, state.read_text().split())
        assert active == 0
        assert 2 <= peak <= 16
        progress = captured.err.splitlines()
        assert len(progress) == len(files)
        matches = [re.fullmatch(r"preflight-lookup: (.+) \((\d+)/(\d+)\)", line) for line in progress]
        assert all(matches)
        assert {m.group(1) for m in matches} == set(files)
        assert [int(m.group(2)) for m in matches] == list(range(1, len(files) + 1))
        assert all(int(m.group(3)) == len(files) for m in matches)
    elif case in ("truncated-impact", "first-unusable"):
        assert (code, text) == (3, (
            f"preflight-lookup: index unusable at {worktree}: incomplete: codegraph impact cut the impact of "
            f"sym_22_0 in {files[22]} short (truncated: true)\n"
            f"fallback: rg -nw <symbol> in {worktree} for each symbol the planned files define; "
            "no codegraph result is shown\n"
        ))
    elif case == "no-files":
        assert (code, text) == (2, "preflight-lookup: no files given\n")
        assert captured.err == ""
    else:
        assert (code, text) == (3, (
            f"preflight-lookup: index unusable at {worktree}: not fresh\n"
            f"fallback: rg -nw <symbol> in {worktree} for each symbol the planned files define; "
            "no codegraph result is shown\n"
        ))
        assert captured.err == ""
