import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]
W = "/work/tree"
STATUS = {
    "initialized": True,
    "lastIndexed": "2026-11-15T16:20:19.987Z",
    "pendingChanges": {"added": 0, "modified": 0, "removed": 0},
    "worktreeMismatch": None,
    "rebuildInProgress": False,
    "index": {"state": "complete"},
}
CHECKPOINT = {"head": "25af", "dirtyHash": None, "pending": 0, "fresh": True, "waitedMs": 0, "timedOut": False}
CHECKPOINT_ARGV = ("codegraph", "checkpoint", "--json", W)
GIT_ARGV = ("git", "-C", W, "rev-parse", "--is-inside-work-tree")
STATUS_ARGV = ("codegraph", "status", "--json", W)
NODE_A = ("codegraph", "node", "-p", W, "--file", "src/a.py", "--symbols-only")
NODE_B = ("codegraph", "node", "-p", W, "--file", "src/b.py", "--symbols-only")
CALL_ALPHA = ("codegraph", "callers", "-p", W, "-j", "-f", "src/a.py", "alpha")
IMPACT_ALPHA = ("codegraph", "impact", "-p", W, "-j", "-f", "src/a.py", "alpha")
CALL_BETA = ("codegraph", "callers", "-p", W, "-j", "-f", "src/a.py", "beta")
IMPACT_BETA = ("codegraph", "impact", "-p", W, "-j", "-f", "src/a.py", "beta")
AFFECT_A = ("codegraph", "affected", "-p", W, "-j", "src/a.py")
AFFECT_AB = ("codegraph", "affected", "-p", W, "-j", "src/a.py", "src/b.py")
ONE_SYMBOL = (
    "**src/a.py** — 1 symbol, no other indexed file depends on it\n\n"
    "**Symbols**\n- `alpha` (function) (x) -> int — :4\n\n"
    "> Drop `symbolsOnly` (or pass `offset`/`limit`) to read the source, like Read.\n"
)
TWO_SYMBOLS = (
    "**src/a.py** — 2 symbols, no other indexed file depends on it\n\n"
    "**Symbols**\n- `alpha` (function) (x) -> int — :4\n"
    "- `beta` (variable) = object — :9\n\n"
    "> Drop `symbolsOnly` (or pass `offset`/`limit`) to read the source, like Read.\n"
)


def ok(value):
    return 0, json.dumps(value), ""


def responses():
    return {
        CHECKPOINT_ARGV: ok(CHECKPOINT),
        STATUS_ARGV: ok(STATUS),
        NODE_A: (0, ONE_SYMBOL, ""),
        CALL_ALPHA: ok({"symbol": "alpha", "callers": [], "total": 0, "limit": 20, "truncated": False}),
        IMPACT_ALPHA: ok({"symbol": "alpha", "targets": [
            {"id": "alpha-id", "name": "alpha", "kind": "function", "filePath": "src/a.py", "startLine": 4},
        ], "affected": []}),
        AFFECT_A: ok({"changedFiles": ["src/a.py"], "affectedTests": [], "totalDependentsTraversed": 0}),
    }


class FakeRunner:
    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, argv):
        self.calls.append(argv[:])
        assert not ({"--fresh", "sync", "index", "init", "upgrade", "unlock"} & set(argv))
        assert tuple(argv) in self.answers, f"unexpected argv: {argv!r}"
        return self.answers[tuple(argv)]


def indexed_lookup(module, files, runner):
    def unexpected_seed(worktree, run):
        pytest.fail("seed must not be called for an indexed tree")

    return module.preflight_lookup(W, files, runner, True, unexpected_seed)


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "preflight_lookup", ROOT / "bin" / "land_v55" / "session" / "preflight_lookup.py"
    )
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


def symbol_answers(answers, path, names):
    for name in names:
        answers[("codegraph", "callers", "-p", W, "-j", "-f", path, name)] = ok({
            "symbol": name, "callers": [], "total": 0, "limit": 20, "truncated": False,
        })
        answers[("codegraph", "impact", "-p", W, "-j", "-f", path, name)] = ok({
            "symbol": name, "targets": [], "affected": [],
        })


def test_node_truncation_at_200_stops_immediately(module):
    names = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa"]
    rows = "".join(f"- `{name}` (function) (x) -> int — :4\n" for name in names * 20)
    answers = responses()
    answers[NODE_A] = (0, "**src/a.py** — 205 symbols\n\n**Symbols**\n" + rows + "- … +5 more\n", "")
    symbol_answers(answers, "src/a.py", names)
    runner = FakeRunner(answers)

    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: index unusable at /work/tree: incomplete: codegraph node cut the symbol list of src/a.py short (200 shown, +5 more)\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(CHECKPOINT_ARGV), list(STATUS_ARGV), list(NODE_A)]


def test_node_200_symbols_without_truncation_is_complete(module):
    names = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa"]
    rows = "".join(f"- `{name}` (function) (x) -> int — :4\n" for name in names * 20)
    answers = responses()
    answers[NODE_A] = (0, "**src/a.py** — 200 symbols\n\n**Symbols**\n" + rows, "")
    symbol_answers(answers, "src/a.py", names)

    rc, text = indexed_lookup(module, ["src/a.py"], FakeRunner(answers))
    assert rc == 0
    assert [line for line in text.splitlines() if line.startswith("  symbol ")] == [
        "  symbol alpha function :4",
        "  symbol beta function :4",
        "  symbol gamma function :4",
        "  symbol delta function :4",
        "  symbol epsilon function :4",
        "  symbol zeta function :4",
        "  symbol eta function :4",
        "  symbol theta function :4",
        "  symbol iota function :4",
        "  symbol kappa function :4",
    ] * 20


@pytest.mark.parametrize(("remaining", "expected"), [
    (0, "preflight-lookup: index unusable at /work/tree: incomplete: codegraph node cut the symbol list of src/a.py short (2 shown, +0 more)\n"),
    (1, "preflight-lookup: index unusable at /work/tree: incomplete: codegraph node cut the symbol list of src/a.py short (2 shown, +1 more)\n"),
    (4800, "preflight-lookup: index unusable at /work/tree: incomplete: codegraph node cut the symbol list of src/a.py short (2 shown, +4800 more)\n"),
])
def test_node_truncation_after_two_symbols(module, remaining, expected):
    answers = responses()
    answers[NODE_A] = (0, TWO_SYMBOLS + f"- … +{remaining} more\n", "")
    symbol_answers(answers, "src/a.py", ["alpha", "beta"])
    runner = FakeRunner(answers)

    assert indexed_lookup(module, ["src/a.py"], runner) == (3, expected + (
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(CHECKPOINT_ARGV), list(STATUS_ARGV), list(NODE_A)]


def test_node_truncation_in_second_file_discards_first_block(module):
    answers = responses()
    answers[NODE_B] = (0, (
        "**src/b.py** — 3 symbols\n\n**Symbols**\n"
        "- `gamma` (function) (x) -> int — :4\n"
        "- `delta` (variable) = object — :9\n"
        "- … +1 more\n"
    ), "")
    symbol_answers(answers, "src/b.py", ["gamma", "delta"])
    answers[AFFECT_AB] = ok({"changedFiles": ["src/a.py", "src/b.py"], "affectedTests": []})
    runner = FakeRunner(answers)

    rc, text = indexed_lookup(module, ["src/a.py", "src/b.py"], runner)
    assert (rc, text) == (3, (
        "preflight-lookup: index unusable at /work/tree: incomplete: codegraph node cut the symbol list of src/b.py short (2 shown, +1 more)\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert "== src/a.py" not in text
    assert runner.calls == [list(argv) for argv in (
        CHECKPOINT_ARGV, STATUS_ARGV, NODE_A, CALL_ALPHA, IMPACT_ALPHA, NODE_B,
    )]


def test_node_output_truncated_stops_immediately(module):
    answers = responses()
    answers[NODE_A] = (0, (
        "**src/a.py** — 3 symbols\n\n**Symbols**\n"
        "- `alpha` (function) (x) -> int — :4\n"
        "- `beta` (variable) = object — :9\n"
        "- `gamma` (function) () -> int — :12\n\n"
        "... (output truncated)\n"
    ), "")
    symbol_answers(answers, "src/a.py", ["alpha", "beta", "gamma"])
    runner = FakeRunner(answers)

    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: index unusable at /work/tree: incomplete: codegraph node cut the symbol list of src/a.py short (3 shown, output truncated)\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(CHECKPOINT_ARGV), list(STATUS_ARGV), list(NODE_A)]


def test_node_symbol_marker_takes_precedence_over_output_truncated(module):
    answers = responses()
    answers[NODE_A] = (0, (
        "**src/a.py** — 10 symbols\n\n**Symbols**\n"
        "- `alpha` (function) (x) -> int — :4\n"
        "- `beta` (variable) = object — :9\n"
        "- `gamma` (function) () -> int — :12\n"
        "- … +7 more\n\n"
        "... (output truncated)\n"
    ), "")
    symbol_answers(answers, "src/a.py", ["alpha", "beta", "gamma"])
    runner = FakeRunner(answers)

    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: index unusable at /work/tree: incomplete: codegraph node cut the symbol list of src/a.py short (3 shown, +7 more)\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(CHECKPOINT_ARGV), list(STATUS_ARGV), list(NODE_A)]


def test_node_output_truncated_phrase_with_suffix_is_complete(module):
    answers = responses()
    answers[NODE_A] = (0, ONE_SYMBOL + "... (output truncated) x\n", "")

    assert indexed_lookup(module, ["src/a.py"], FakeRunner(answers)) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    (no impact)\n== tests\n  (no tests found by codegraph affected)\n"
    ))


def test_node_dependents_header_more_is_not_truncation(module):
    answers = responses()
    answers[NODE_A] = (0, (
        "**src/a.py** — 2 symbols, used by 9 files: a, b, c, d, e, f, g, h, +1 more\n\n"
        "**Symbols**\n- `alpha` (function) (x) -> int — :4\n"
        "- `beta` (variable) = object — :9\n"
    ), "")
    symbol_answers(answers, "src/a.py", ["alpha", "beta"])

    assert indexed_lookup(module, ["src/a.py"], FakeRunner(answers)) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n"
        "  symbol alpha function :4\n    (no callers)\n    (no impact)\n"
        "  symbol beta variable :9\n    (no callers)\n    (no impact)\n"
        "== tests\n  (no tests found by codegraph affected)\n"
    ))


def test_impact_truncation_discards_partial_result(module):
    answers = responses()
    answers[IMPACT_ALPHA] = ok({
        "symbol": "alpha", "targets": [], "affected": [], "truncated": True,
    })
    runner = FakeRunner(answers)

    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: index unusable at /work/tree: incomplete: codegraph impact cut the impact of alpha in src/a.py short (truncated: true)\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(argv) for argv in (
        CHECKPOINT_ARGV, STATUS_ARGV, NODE_A, CALL_ALPHA, IMPACT_ALPHA,
    )]


def test_impact_explicitly_not_truncated_is_complete(module):
    answers = responses()
    answers[IMPACT_ALPHA] = ok({
        "symbol": "alpha", "targets": [], "truncated": False,
        "affected": [{"name": "consumer", "kind": "function", "filePath": "src/use.py", "startLine": 12}],
    })

    assert indexed_lookup(module, ["src/a.py"], FakeRunner(answers)) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    impact consumer src/use.py:12\n"
        "== tests\n  (no tests found by codegraph affected)\n"
    ))


def test_impact_absent_truncated_key_is_complete(module):
    answers = responses()
    answers[IMPACT_ALPHA] = ok({
        "symbol": "alpha", "targets": [],
        "affected": [{"name": "consumer", "kind": "function", "filePath": "src/use.py", "startLine": 12}],
    })

    assert indexed_lookup(module, ["src/a.py"], FakeRunner(answers)) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    impact consumer src/use.py:12\n"
        "== tests\n  (no tests found by codegraph affected)\n"
    ))


def test_callers_impact_and_ordered_commands(module):
    answers = responses()
    answers[NODE_A] = (0, TWO_SYMBOLS, "")
    answers[CALL_ALPHA] = ok({"symbol": "alpha", "callers": [
        {"name": "use_alpha", "kind": "function", "filePath": "src/use.py", "startLine": 12},
        {"name": "test_alpha", "kind": "function", "filePath": "tests/test_a.py", "startLine": 7},
    ], "total": 2, "limit": 20, "truncated": False})
    answers[IMPACT_ALPHA] = ok({"symbol": "alpha", "targets": [
        {"id": "alpha-id", "name": "alpha", "kind": "function", "filePath": "src/a.py", "startLine": 4},
    ], "affected": [
        {"name": "alpha", "kind": "function", "filePath": "src/a.py", "startLine": 4},
        {"name": "use_alpha", "kind": "function", "filePath": "src/use.py", "startLine": 12},
    ]})
    answers[CALL_BETA] = ok({"symbol": "beta", "callers": [
        {"name": "use_beta", "filePath": "src/use.py", "startLine": 19},
    ], "total": 1, "limit": 20, "truncated": False})
    answers[IMPACT_BETA] = ok({"symbol": "beta", "targets": [
        {"id": "beta-id", "name": "beta", "kind": "variable", "filePath": "src/a.py", "startLine": 9},
    ], "affected": [
        {"name": "beta", "kind": "variable", "filePath": "src/a.py", "startLine": 9},
        {"name": "consumer", "kind": "function", "filePath": "src/consumer.py", "startLine": 3},
    ]})
    answers[AFFECT_A] = ok({"changedFiles": ["src/a.py"], "affectedTests": ["tests/test_a.py"]})
    runner = FakeRunner(answers)

    assert indexed_lookup(module, ["src/a.py"], runner) == (0, (
        "preflight-lookup: /work/tree\n"
        "== src/a.py\n"
        "  symbol alpha function :4\n"
        "    caller use_alpha src/use.py:12\n"
        "    caller test_alpha tests/test_a.py:7\n"
        "    impact use_alpha src/use.py:12\n"
        "  symbol beta variable :9\n"
        "    caller use_beta src/use.py:19\n"
        "    impact consumer src/consumer.py:3\n"
        "== tests\n"
        "  test tests/test_a.py\n"
    ))
    assert runner.calls == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["codegraph", "status", "--json", "/work/tree"],
        ["codegraph", "node", "-p", "/work/tree", "--file", "src/a.py", "--symbols-only"],
        ["codegraph", "callers", "-p", "/work/tree", "-j", "-f", "src/a.py", "alpha"],
        ["codegraph", "impact", "-p", "/work/tree", "-j", "-f", "src/a.py", "alpha"],
        ["codegraph", "callers", "-p", "/work/tree", "-j", "-f", "src/a.py", "beta"],
        ["codegraph", "impact", "-p", "/work/tree", "-j", "-f", "src/a.py", "beta"],
        ["codegraph", "affected", "-p", "/work/tree", "-j", "src/a.py"],
    ]
    assert all(not ({"--fresh", "sync", "index", "init", "upgrade", "unlock"} & set(argv)) for argv in runner.calls)


def test_target_only_impact_and_no_callers(module):
    answers = responses()
    answers[IMPACT_ALPHA] = ok({"symbol": "alpha", "targets": [
        {"id": "alpha-id", "name": "alpha", "kind": "function", "filePath": "src/a.py", "startLine": 4},
    ], "affected": [
        {"name": "alpha", "kind": "function", "filePath": "src/a.py", "startLine": 4},
    ]})
    assert indexed_lookup(module, ["src/a.py"], FakeRunner(answers)) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    (no impact)\n== tests\n  (no tests found by codegraph affected)\n"
    ))


def test_impact_same_name_in_different_file_is_printed(module):
    answers = responses()
    answers[IMPACT_ALPHA] = ok({"symbol": "alpha", "targets": [
        {"id": "alpha-id", "name": "alpha", "kind": "function", "filePath": "src/a.py", "startLine": 4},
    ], "affected": [
        {"name": "alpha", "kind": "function", "filePath": "src/a.py", "startLine": 4},
        {"name": "alpha", "kind": "function", "filePath": "src/other.py", "startLine": 4},
    ]})
    assert indexed_lookup(module, ["src/a.py"], FakeRunner(answers)) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    impact alpha src/other.py:4\n"
        "== tests\n  (no tests found by codegraph affected)\n"
    ))


def test_truncated_callers(module):
    answers = responses()
    answers[CALL_ALPHA] = ok({"symbol": "alpha", "callers": [
        {"name": "first", "filePath": "src/use.py", "startLine": 8},
    ], "total": 21, "limit": 20, "truncated": True})
    assert indexed_lookup(module, ["src/a.py"], FakeRunner(answers)) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    caller first src/use.py:8\n    (callers truncated at 20)\n"
        "    (no impact)\n== tests\n  (no tests found by codegraph affected)\n"
    ))


def test_affected_lists_tests_for_two_files(module):
    answers = responses()
    del answers[AFFECT_A]
    answers[NODE_B] = (0, "**src/b.py** — 0 symbols\n\n**Symbols**\n", "")
    answers[AFFECT_AB] = ok({"changedFiles": ["src/a.py", "src/b.py"], "affectedTests": [
        "tests/test_b.py", "tests/test_a.py",
    ], "totalDependentsTraversed": 2})
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py", "src/b.py"], runner) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    (no impact)\n== src/b.py\n  (no symbols)\n"
        "== tests\n  test tests/test_b.py\n  test tests/test_a.py\n"
    ))
    assert runner.calls == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["codegraph", "status", "--json", "/work/tree"],
        ["codegraph", "node", "-p", "/work/tree", "--file", "src/a.py", "--symbols-only"],
        ["codegraph", "callers", "-p", "/work/tree", "-j", "-f", "src/a.py", "alpha"],
        ["codegraph", "impact", "-p", "/work/tree", "-j", "-f", "src/a.py", "alpha"],
        ["codegraph", "node", "-p", "/work/tree", "--file", "src/b.py", "--symbols-only"],
        ["codegraph", "affected", "-p", "/work/tree", "-j", "src/a.py", "src/b.py"],
    ]


def test_unindexed_file_skips_symbol_queries(module):
    answers = responses()
    answers[NODE_A] = (0, 'No indexed file matches "src/a.py". Codegraph indexes source files; configs/docs it doesn\'t parse won\'t appear — Read those directly.\n', "")
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py"], runner) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  (not in the index)\n"
        "== tests\n  (no tests found by codegraph affected)\n"
    ))
    assert runner.calls == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["codegraph", "status", "--json", "/work/tree"],
        ["codegraph", "node", "-p", "/work/tree", "--file", "src/a.py", "--symbols-only"],
        ["codegraph", "affected", "-p", "/work/tree", "-j", "src/a.py"],
    ]


def test_empty_files_never_calls_runner(module):
    runner = FakeRunner({})
    assert indexed_lookup(module, [], runner) == (2, "preflight-lookup: no files given\n")
    assert runner.calls == []


@pytest.mark.parametrize(("status_result", "reason"), [
    ((1, "", "status boom\nmore"), "codegraph status exited 1: status boom"),
    ((0, "not json", ""), "codegraph status gave no JSON"),
    (ok({**STATUS, "initialized": False}), "no index"),
    (ok({**STATUS, "rebuildInProgress": True}), "a rebuild is running"),
    (ok({**STATUS, "worktreeMismatch": "/other/tree"}), "index belongs to another tree: /other/tree"),
    (ok({**STATUS, "index": {"state": "building"}}), "index state building"),
    (ok({**STATUS, "initialized": False, "rebuildInProgress": True, "index": {"state": "building"}}), "no index"),
])
def test_unusable_status_returns_fallback_only(module, status_result, reason):
    runner = FakeRunner({CHECKPOINT_ARGV: ok(CHECKPOINT), STATUS_ARGV: status_result})
    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        f"preflight-lookup: index unusable at /work/tree: {reason}\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["codegraph", "status", "--json", "/work/tree"],
    ]


@pytest.mark.parametrize(("argv", "result", "reason"), [
    (NODE_A, (2, "", "node boom\nmore"), "codegraph node exited 2: node boom"),
    (CALL_ALPHA, (1, "", "boom\nmore"), "codegraph callers exited 1: boom"),
    (IMPACT_ALPHA, (4, "", ""), "codegraph impact exited 4: "),
    (AFFECT_A, (5, "", "affected boom"), "codegraph affected exited 5: affected boom"),
    (CALL_ALPHA, (0, "not json", ""), "codegraph callers gave no JSON"),
    (IMPACT_ALPHA, (0, "not json", ""), "codegraph impact gave no JSON"),
    (AFFECT_A, (0, "not json", ""), "codegraph affected gave no JSON"),
])
def test_later_failure_discards_partial_results(module, argv, result, reason):
    answers = responses()
    answers[argv] = result
    rc, text = indexed_lookup(module, ["src/a.py"], FakeRunner(answers))
    assert (rc, text) == (3, (
        f"preflight-lookup: index unusable at /work/tree: {reason}\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert "== " not in text


def test_fresh_checkpoint_proceeds_to_lookup(module):
    runner = FakeRunner(responses())
    assert indexed_lookup(module, ["src/a.py"], runner) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    (no impact)\n== tests\n  (no tests found by codegraph affected)\n"
    ))
    assert runner.calls == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["codegraph", "status", "--json", "/work/tree"],
        ["codegraph", "node", "-p", "/work/tree", "--file", "src/a.py", "--symbols-only"],
        ["codegraph", "callers", "-p", "/work/tree", "-j", "-f", "src/a.py", "alpha"],
        ["codegraph", "impact", "-p", "/work/tree", "-j", "-f", "src/a.py", "alpha"],
        ["codegraph", "affected", "-p", "/work/tree", "-j", "src/a.py"],
    ]


def test_fresh_checkpoint_ignores_status_pending_changes(module):
    answers = responses()
    answers[STATUS_ARGV] = ok({**STATUS, "pendingChanges": {"added": 217, "modified": 74, "removed": 33}})
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py"], runner) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    (no impact)\n== tests\n  (no tests found by codegraph affected)\n"
    ))
    assert runner.calls[0:2] == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["codegraph", "status", "--json", "/work/tree"],
    ]


@pytest.mark.parametrize("rc", [0, 3])
def test_not_fresh_checkpoint_with_pending_files(module, rc):
    answers = responses()
    answers[CHECKPOINT_ARGV] = (rc, json.dumps({**CHECKPOINT, "fresh": False, "pending": 356}), "")
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: index unusable at /work/tree: not fresh: 356 files pending\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [["codegraph", "checkpoint", "--json", "/work/tree"]]


def test_not_fresh_checkpoint_without_pending_files(module):
    answers = responses()
    answers[CHECKPOINT_ARGV] = (3, json.dumps({**CHECKPOINT, "fresh": False}), "")
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: index unusable at /work/tree: not fresh\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [["codegraph", "checkpoint", "--json", "/work/tree"]]


def test_fresh_checkpoint_with_pending_files_is_unusable(module):
    answers = responses()
    answers[CHECKPOINT_ARGV] = ok({**CHECKPOINT, "pending": 2})
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: index unusable at /work/tree: not fresh: 2 files pending\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [["codegraph", "checkpoint", "--json", "/work/tree"]]


def test_fresh_checkpoint_with_one_pending_file_is_unusable(module):
    runner = FakeRunner({CHECKPOINT_ARGV: ok({
        "head": "25af", "dirtyHash": None, "pending": 1, "fresh": True, "waitedMs": 0, "timedOut": False,
    })})
    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: index unusable at /work/tree: not fresh: 1 files pending\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [["codegraph", "checkpoint", "--json", "/work/tree"]]


def test_not_fresh_checkpoint_makes_no_further_runner_call(module):
    answers = responses()
    answers[CHECKPOINT_ARGV] = (3, json.dumps({**CHECKPOINT, "fresh": False, "pending": 1}), "")
    runner = FakeRunner(answers)
    indexed_lookup(module, ["src/a.py"], runner)
    assert runner.calls == [["codegraph", "checkpoint", "--json", "/work/tree"]]


@pytest.mark.parametrize("git_result", [
    (128, "", "fatal: not a git repository\n"),
    (0, "false\n", ""),
])
def test_unusable_checkpoint_outside_git(module, git_result):
    answers = responses()
    answers[CHECKPOINT_ARGV] = (1, "", "✗ CodeGraph not initialized in /work/tree\n")
    answers[GIT_ARGV] = git_result
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        "preflight-lookup: no index: /work/tree is outside git (R-46); fallback: rg -nw <symbol> in /work/tree "
        "for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["git", "-C", "/work/tree", "rev-parse", "--is-inside-work-tree"],
    ]


@pytest.mark.parametrize(("git_result", "reason"), [
    ((127, "", "git not found on PATH\n"), "git rev-parse exited 127: git not found on PATH"),
    ((124, "", "git timed out after 600 s\n"), "git rev-parse exited 124: git timed out after 600 s"),
    ((128, "", "fatal: detected dubious ownership in repository at '/work/tree'\nmore\n"),
     "git rev-parse exited 128: fatal: detected dubious ownership in repository at '/work/tree'"),
    ((0, "maybe\n", ""), "git rev-parse gave no answer"),
])
def test_unusable_checkpoint_git_gives_no_answer(module, git_result, reason):
    answers = responses()
    answers[CHECKPOINT_ARGV] = (1, "", "✗ CodeGraph not initialized in /work/tree\n")
    answers[GIT_ARGV] = git_result
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        f"preflight-lookup: index unusable at /work/tree: {reason}\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["git", "-C", "/work/tree", "rev-parse", "--is-inside-work-tree"],
    ]


@pytest.mark.parametrize("indexed", [True, False])
def test_no_files_never_runs_or_seeds_for_either_index_state(module, indexed):
    runner = FakeRunner({})
    seed = Mock()
    assert module.preflight_lookup(W, [], runner, indexed, seed) == (2, "preflight-lookup: no files given\n")
    assert runner.calls == []
    seed.assert_not_called()


@pytest.mark.parametrize("git_result", [
    (0, "false\n", ""),
    (128, "", "fatal: not a git repository (or any of the parent directories): .git\n"),
])
@pytest.mark.parametrize("seed_enabled", [True, False])
def test_missing_index_outside_git_never_seeds(module, git_result, seed_enabled):
    runner = FakeRunner({GIT_ARGV: git_result})
    seed = Mock() if seed_enabled else None
    assert module.preflight_lookup(W, ["src/a.py"], runner, False, seed) == (3, (
        "preflight-lookup: no index: /work/tree is outside git (R-46); fallback: rg -nw <symbol> in /work/tree "
        "for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(GIT_ARGV)]
    if seed is not None:
        seed.assert_not_called()


@pytest.mark.parametrize(("git_result", "reason"), [
    ((128, "", "fatal: detected dubious ownership in repository at '/work/tree'\nmore\n"),
     "git rev-parse exited 128: fatal: detected dubious ownership in repository at '/work/tree'"),
    ((0, "maybe\n", ""), "git rev-parse gave no answer"),
])
def test_missing_index_git_no_answer_never_seeds(module, git_result, reason):
    runner = FakeRunner({GIT_ARGV: git_result})
    seed = Mock()
    assert module.preflight_lookup(W, ["src/a.py"], runner, False, seed) == (3, (
        f"preflight-lookup: index unusable at /work/tree: {reason}\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(GIT_ARGV)]
    seed.assert_not_called()


def test_missing_index_seed_switch_off(module):
    runner = FakeRunner({GIT_ARGV: (0, "true\n", "")})
    assert module.preflight_lookup(W, ["src/a.py"], runner, False, None) == (3, (
        "preflight-lookup: index unusable at /work/tree: no index, and the team's [land] seed_index switch is off\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(GIT_ARGV)]


@pytest.mark.parametrize("reason", ["seed failed: boom", ""])
def test_missing_index_seed_failure_including_empty_reason(module, reason):
    runner = FakeRunner({GIT_ARGV: (0, "true\n", "")})
    seed = Mock(return_value=reason)
    assert module.preflight_lookup(W, ["src/a.py"], runner, False, seed) == (3, (
        f"preflight-lookup: index unusable at /work/tree: codeteam-seed-index: {reason}\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(GIT_ARGV)]
    seed.assert_called_once_with(W, runner)


def test_missing_index_successful_seed_precedes_fresh_lookup(module):
    answers = responses()
    answers[GIT_ARGV] = (0, "true\n", "")
    runner = FakeRunner(answers)

    def seed_before_checkpoint(worktree, run):
        assert runner.calls == [list(GIT_ARGV)]
        return None

    seed = Mock(side_effect=seed_before_checkpoint)
    assert module.preflight_lookup(W, ["src/a.py"], runner, False, seed) == (0, (
        "preflight-lookup: /work/tree\n== src/a.py\n  symbol alpha function :4\n"
        "    (no callers)\n    (no impact)\n== tests\n  (no tests found by codegraph affected)\n"
    ))
    assert runner.calls == [list(argv) for argv in (
        GIT_ARGV, CHECKPOINT_ARGV, STATUS_ARGV, NODE_A, CALL_ALPHA, IMPACT_ALPHA, AFFECT_A,
    )]
    seed.assert_called_once_with(W, runner)


def test_missing_index_seeded_stale_checkpoint_is_refused(module):
    runner = FakeRunner({
        GIT_ARGV: (0, "true\n", ""),
        CHECKPOINT_ARGV: (3, json.dumps({**CHECKPOINT, "fresh": False, "pending": 2}), ""),
    })
    seed = Mock(return_value=None)
    assert module.preflight_lookup(W, ["src/a.py"], runner, False, seed) == (3, (
        "preflight-lookup: index unusable at /work/tree: not fresh: 2 files pending\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [list(GIT_ARGV), list(CHECKPOINT_ARGV)]
    seed.assert_called_once_with(W, runner)


@pytest.mark.parametrize(("checkpoint_result", "reason"), [
    ((1, "", "✗ CodeGraph not initialized in /work/tree\nmore\n"),
     "codegraph checkpoint exited 1: ✗ CodeGraph not initialized in /work/tree"),
    ((0, "not json", ""), "codegraph checkpoint gave no JSON"),
    ((3, "not json", ""), "codegraph checkpoint gave no JSON"),
])
def test_unusable_checkpoint_inside_git(module, checkpoint_result, reason):
    answers = responses()
    answers[CHECKPOINT_ARGV] = checkpoint_result
    answers[GIT_ARGV] = (0, "true\n", "")
    runner = FakeRunner(answers)
    assert indexed_lookup(module, ["src/a.py"], runner) == (3, (
        f"preflight-lookup: index unusable at /work/tree: {reason}\n"
        "fallback: rg -nw <symbol> in /work/tree for each symbol the planned files define; no codegraph result is shown\n"
    ))
    assert runner.calls == [
        ["codegraph", "checkpoint", "--json", "/work/tree"],
        ["git", "-C", "/work/tree", "rev-parse", "--is-inside-work-tree"],
    ]
