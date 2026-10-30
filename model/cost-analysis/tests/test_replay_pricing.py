"""Gates for replay_pricing.py: one test per behaviour described in its module docstring. The behaviours:
de-duplication of stream calls by message.id; per-model pricing from modelUsage, with a subagent on another model;
an unpriced model is never priced at zero; a running run is listed and not read; the modelUsage-minus-stream
shortfall; the long-context tier share; a run with nothing to price; refusal to write inside the results folder;
the 5m/1h cache-write split; and the JSON and CSV outputs, including the CSV command column.

Each test builds synthetic run folders in tmp_path, shaped like the real /private/tmp/rr-results runs:
command.json, result.json (status, returncode, elapsed_s, fingerprint, case, effort_label) and stream.jsonl
(a system/init event with "model" and no timestamp, assistant and user tool_result events with timestamps, and a
final result event with modelUsage and no timestamp).

Every modelUsage entry carries costUSD = WRONG_COST and the result event total_cost_usd = WRONG_COST, so a script
that reads either instead of pricing tokens through prices.py fails here.

Expected dollar figures are worked by hand from prices.PRICE ($ per 1M: input, 5m write, 1h write, cache read,
output): sol (2, 2, 2, .10, 10), sol above SOL_BIG (4, 4, 4, .20, 15), opus (4, 5, 8, .20, 20).

replay_pricing.py imports `prices` through a sys.path entry for its own directory, so the long-context test patches
SOL_BIG on the script's `prices` attribute, which is the module prices.price reads. The script is loaded by path,
as pytest puts only tests/ on sys.path; the load sits in a fixture so each test reports its own failure.
"""
import builtins
import csv
import importlib.util
import json
import os
import shlex
import sys

import pytest

ZONE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPLAY_PATH = os.path.join(ZONE, "replay_pricing.py")

# A cost no real run has: any test total near it means the script read costUSD or total_cost_usd.
WRONG_COST = 98765.0
SOL_KEY = "gpt-6.1-sol(xhigh)[1m]"
OPUS = "claude-opus-5-5"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def rp():
    return _load("replay_pricing_under_test", REPLAY_PATH)


# ---- synthetic run folders ----

def _usage(inp=0, out=0, read=0, w5=None, w1=None, creation=None):
    """Stream message usage. w5/w1 add a cache_creation breakdown; creation alone gives only the flat total."""
    u = {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": read}
    if w5 is not None or w1 is not None:
        u["cache_creation"] = {"ephemeral_5m_input_tokens": w5 or 0, "ephemeral_1h_input_tokens": w1 or 0}
        u["cache_creation_input_tokens"] = (w5 or 0) + (w1 or 0)
    elif creation is not None:
        u["cache_creation_input_tokens"] = creation
    return u


def _assistant(mid, usage, ts, model=None, content=None, parent=None):
    msg = {"id": mid, "usage": usage, "content": content if content is not None else [{"type": "text", "text": "x"}]}
    if model is not None:
        msg["model"] = model
    return {"type": "assistant", "message": msg, "parent_tool_use_id": parent, "timestamp": ts}


def _tool_result(tool_use_id, ts):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": tool_use_id}]},
            "timestamp": ts}


def _mu(inp=0, out=0, read=0, creation=0, thinking=0):
    return {"inputTokens": inp, "outputTokens": out, "cacheReadInputTokens": read,
            "cacheCreationInputTokens": creation, "thinkingTokens": thinking,
            "costUSD": WRONG_COST, "costBasis": "estimated"}


def _result_event(model_usage, num_turns=1, duration_ms=60000, duration_api_ms=30000):
    return {"type": "result", "subtype": "success", "num_turns": num_turns, "duration_ms": duration_ms,
            "duration_api_ms": duration_api_ms, "total_cost_usd": WRONG_COST,
            "usage": {"input_tokens": 0, "output_tokens": 0}, "modelUsage": model_usage}


def _make_run(root, name, events, model_usage, init_model=SOL_KEY, case="case-a", effort="xhigh", **result_kw):
    """result_kw (num_turns, duration_ms, duration_api_ms) overrides the result event's defaults."""
    d = root / name
    d.mkdir(parents=True)
    (d / "command.json").write_text(json.dumps({"argv": ["claude", "-p", "--model", init_model]}))
    (d / "result.json").write_text(json.dumps({"status": "ok", "returncode": 0, "elapsed_s": 61.0,
                                               "fingerprint": "fp-" + name, "case": case, "effort_label": effort}))
    lines = ([{"type": "system", "subtype": "init", "model": init_model}] + events
             + [_result_event(model_usage, **result_kw)])
    (d / "stream.jsonl").write_text("".join(json.dumps(e) + "\n" for e in lines))
    return d


# ---- vectors ----

def test_v1_dedupe_by_message_id(rp, tmp_path):
    u = _usage(inp=100, out=5, read=50)
    ev = [_assistant("m1", u, "2026-10-30T10:00:0%dZ" % i, model="gpt-6.1-sol") for i in range(3)]
    d = _make_run(tmp_path, "r1", ev, {SOL_KEY: _mu(inp=100, out=5, read=50)})
    m = rp.run_record(str(d))["models"][SOL_KEY]
    assert m["stream_sums"]["input"] == 100
    assert m["stream_sums"]["cache_read"] == 50
    assert m["stream_sums"]["output"] == 5
    assert m["calls"] == 1


def test_v2_per_model_pricing_with_subagent(rp, tmp_path):
    ev = [
        _assistant("s1", _usage(inp=200, out=10, read=300), "2026-10-30T10:00:00Z", model="gpt-6.1-sol",
                   content=[{"type": "tool_use", "id": "toolu_x", "name": "Agent", "input": {}}]),
        _assistant("o1", _usage(inp=100, out=10, read=300, w5=200, w1=0), "2026-10-30T10:00:05Z", model=OPUS,
                   parent="toolu_x"),
        _tool_result("toolu_x", "2026-10-30T10:00:20Z"),
        _assistant("s2", _usage(inp=100, out=10, read=400), "2026-10-30T10:00:30Z"),  # no model: init's
    ]
    mu = {SOL_KEY: _mu(inp=1_000_000, read=1_000_000, creation=0, out=100_000),
          OPUS: _mu(inp=1_000, read=1_000_000, creation=100_000, out=10_000)}
    rec = rp.run_record(str(_make_run(tmp_path, "r2", ev, mu)))
    sol, opus = rec["models"][SOL_KEY], rec["models"][OPUS]
    # sol: 1M*2 + 1M*.10 + 0.1M*10, per 1e6
    assert sol["cost_usd"] == pytest.approx(3.10, abs=1e-9)
    assert sol["calls"] == 2
    # opus: 1k*4 + 1M*.20 + 100k*5 (all 5m) + 10k*20, per 1e6
    assert opus["cost_usd"] == pytest.approx(0.904, abs=1e-9)
    assert opus["calls"] == 1
    assert rec["cost_usd"] == pytest.approx(4.004, abs=1e-9)


def test_v3_unpriced_model_not_priced_at_zero(rp, tmp_path):
    ev = [_assistant("s1", _usage(inp=200, out=10), "2026-10-30T10:00:00Z", model="gpt-6.1-sol")]
    mu = {SOL_KEY: _mu(inp=1_000_000, out=100_000), "mystery-model-9": _mu(inp=5_000, out=500, read=1_000)}
    rec = rp.run_record(str(_make_run(tmp_path, "r3", ev, mu)))
    mystery = rec["models"]["mystery-model-9"]
    assert mystery["cost_usd"] is None
    assert mystery["priced"] is False
    assert "mystery-model-9" in rec["unpriced_models"]
    assert rec["cost_complete"] is False
    # sol alone: 1M*2 + 0.1M*10, per 1e6
    assert rec["models"][SOL_KEY]["priced"] is True
    assert rec["cost_usd"] == pytest.approx(rec["models"][SOL_KEY]["cost_usd"], abs=1e-9)
    assert rec["cost_usd"] == pytest.approx(3.0, abs=1e-9)


def test_v4_running_run_listed_not_priced(rp, tmp_path, monkeypatch):
    ev = [_assistant("s1", _usage(inp=200, out=10), "2026-10-30T10:00:00Z", model="gpt-6.1-sol")]
    _make_run(tmp_path, "a-done", ev, {SOL_KEY: _mu(inp=200, out=10)})
    running = tmp_path / "b-running"
    running.mkdir()
    # Shaped like a live run: a half-written line and no result.json. The script skips malformed lines, so the
    # content alone proves nothing; the open() recorder below is what shows no file in the folder is read.
    (running / "stream.jsonl").write_text("{partial line, still being written\n")
    opened = []
    real_open = builtins.open

    def recording_open(file, *a, **kw):
        if isinstance(file, (str, bytes, os.PathLike)):
            opened.append(os.fspath(file))
        return real_open(file, *a, **kw)

    monkeypatch.setattr(builtins, "open", recording_open)
    rep = rp.scan(str(tmp_path))
    monkeypatch.undo()
    assert rep["running"] == ["b-running"]
    assert [r["run"] for r in rep["runs"]] == ["a-done"]
    assert any(p.startswith(str(tmp_path / "a-done")) for p in opened)  # the recorder does see the script's reads
    assert not [p for p in opened if p.startswith(str(running) + os.sep)]


def test_v5_token_shortfall(rp, tmp_path):
    ev = [_assistant("s1", _usage(inp=300, out=0), "2026-10-30T10:00:00Z", model="gpt-6.1-sol")]
    rec = rp.run_record(str(_make_run(tmp_path, "r5", ev, {SOL_KEY: _mu(inp=1_000, out=50)})))
    short = rec["models"][SOL_KEY]["shortfall"]
    assert short["input"] == 700
    assert short["output"] == 50


def test_v6_long_context_tier(rp, tmp_path, monkeypatch):
    monkeypatch.setattr(rp.prices, "SOL_BIG", 1000)
    ev = [_assistant("s1", _usage(inp=2000), "2026-10-30T10:00:00Z", model="gpt-6.1-sol"),
          _assistant("s2", _usage(inp=500), "2026-10-30T10:00:10Z", model="gpt-6.1-sol")]
    rec = rp.run_record(str(_make_run(tmp_path, "r6", ev, {SOL_KEY: _mu(inp=1_000_000, out=100_000)})))
    sol = rec["models"][SOL_KEY]
    assert sol["long_calls"] == 1
    assert sol["tier_share"]["input"] == pytest.approx(0.8)
    assert sol["tier_share"]["output"] == pytest.approx(0.5)
    # 1M*(0.2*2 + 0.8*4) + 0.1M*(0.5*10 + 0.5*15), per 1e6 = 3.6 + 1.25
    assert sol["cost_usd"] == pytest.approx(4.85, abs=1e-9)


def test_v7_nothing_to_price(rp, tmp_path):
    ev = [_assistant("syn1", _usage(), "2026-10-30T10:00:00Z", model="<synthetic>")]
    _make_run(tmp_path, "r7", ev, {})
    rep = rp.scan(str(tmp_path))
    assert rep["nothing_to_price"] == ["r7"]
    assert rep["runs"] == []


def test_v8_refuses_out_inside_results(rp, tmp_path, monkeypatch, capsys):
    results = tmp_path / "results"
    ev = [_assistant("s1", _usage(inp=200, out=10), "2026-10-30T10:00:00Z", model="gpt-6.1-sol")]
    _make_run(results, "r8", ev, {SOL_KEY: _mu(inp=200, out=10)})
    before = sorted(p for p in results.rglob("*"))
    monkeypatch.setattr(sys, "argv", ["replay_pricing.py", "--results", str(results),
                                      "--out", str(results / "replay-pricing")])
    try:
        code = rp.main()
    except SystemExit as e:
        code = e.code
    assert code not in (None, 0)
    assert capsys.readouterr().err.strip() != ""
    assert sorted(p for p in results.rglob("*")) == before


def test_v9_cache_write_split(rp, tmp_path):
    ev = [_assistant("o1", _usage(inp=10, w5=300, w1=100), "2026-10-30T10:00:00Z", model=OPUS)]
    rec = rp.run_record(str(_make_run(tmp_path, "r9", ev, {OPUS: _mu(creation=1000)}, init_model=OPUS)))
    opus = rec["models"][OPUS]
    assert opus["tokens"]["cache_write_5m"] == 750
    assert opus["tokens"]["cache_write_1h"] == 250
    # Only writes carry tokens: 750*5 + 250*8, per 1e6
    assert opus["cost_usd"] == pytest.approx((750 * 5 + 250 * 8) / 1e6, abs=1e-12)


def test_v10_outputs_json_and_csv(rp, tmp_path):
    results = tmp_path / "results"
    ev = [_assistant("s1", _usage(inp=200, out=10), "2026-10-30T10:00:00Z", model="gpt-6.1-sol")]
    _make_run(results, "ra", ev, {SOL_KEY: _mu(inp=200, out=10)})
    _make_run(results, "rb", ev, {SOL_KEY: _mu(inp=200, out=10), "mystery-model-9": _mu(inp=50, out=5)})
    rep = rp.scan(str(results))
    prefix = str(tmp_path / "out")
    rp.write_outputs(rep, prefix)
    with open(prefix + ".json") as f:
        back = json.load(f)
    assert [r["run"] for r in back["runs"]] == ["ra", "rb"]
    with open(prefix + ".csv", newline="") as f:
        rows = list(csv.DictReader(f))
    totals = [r["run"] for r in rows if r["model"] == "TOTAL"]
    assert sorted(totals) == ["ra", "rb"]
    mystery = [r for r in rows if r["model"] == "mystery-model-9"]
    assert len(mystery) == 1 and mystery[0]["cost_usd"] == ""
    # The command column is the replay_pricing invocation that produced the figures, not the run's own argv.
    assert all(r["command"] == back["command"] for r in rows)
    assert "replay_pricing.py" in back["command"]


# ---- review rework: the read-only guard, the exact command, timing, unreadable runs ----

def _one_run(results, name="r1"):
    ev = [_assistant("s1", _usage(inp=200, out=10), "2026-10-30T10:00:00Z", model="gpt-6.1-sol")]
    return _make_run(results, name, ev, {SOL_KEY: _mu(inp=200, out=10)})


def _run_main(rp, monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["replay_pricing.py"] + list(args))
    try:
        return rp.main()
    except SystemExit as e:
        return e.code


def test_refuses_out_through_case_alias_of_results(rp, tmp_path, monkeypatch, capsys):
    results = tmp_path / "res"
    _one_run(results)
    if not (tmp_path / "RES").exists():
        pytest.skip("case-sensitive filesystem: RES is not an alias of res")
    before = sorted(p for p in results.rglob("*"))
    code = _run_main(rp, monkeypatch, "--results", str(results), "--out", str(tmp_path / "RES" / "p"))
    assert code not in (None, 0)
    assert capsys.readouterr().err.strip() != ""
    assert sorted(p for p in results.rglob("*")) == before


def test_hardlinked_output_does_not_truncate_input(rp, tmp_path, monkeypatch):
    results = tmp_path / "results"
    run_file = _one_run(results) / "result.json"
    original = run_file.read_bytes()
    out = tmp_path / "out"
    out.mkdir()
    os.link(run_file, out / "p.json")  # PREFIX.json is the same inode as an input file
    assert _run_main(rp, monkeypatch, "--results", str(results), "--out", str(out / "p")) == 0
    assert run_file.read_bytes() == original
    with open(out / "p.json") as f:
        assert [r["run"] for r in json.load(f)["runs"]] == ["r1"]


def test_command_is_exact_invocation(rp, tmp_path, monkeypatch):
    results, prefix = tmp_path / "results", tmp_path / "p"
    _one_run(results)
    orig = ["/opt/homebrew/bin/python3", "-I", "x/replay_pricing.py", "--results", str(results), "--out", str(prefix)]
    monkeypatch.setattr(sys, "orig_argv", orig)
    assert _run_main(rp, monkeypatch, "--results", str(results), "--out", str(prefix)) == 0
    with open(str(prefix) + ".json") as f:
        back = json.load(f)
    assert back["command"] == shlex.join(orig)
    assert all(r["command"] == shlex.join(orig) for r in back["runs"])
    with open(str(prefix) + ".csv", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and all(r["command"] == shlex.join(orig) for r in rows)


def test_timing_and_turns(rp, tmp_path):
    # t1 runs 0-10 s and t2 5-15 s (overlapping); t3 never gets a result. Union 15 s, plain sum 20 s.
    tu = lambda i: [{"type": "tool_use", "id": i, "name": "Bash", "input": {}}]
    ev = [_assistant("m1", _usage(inp=10), "2026-10-30T10:00:00Z", model="gpt-6.1-sol", content=tu("t1")),
          _assistant("m2", _usage(inp=10), "2026-10-30T10:00:05Z", model="gpt-6.1-sol", content=tu("t2")),
          _tool_result("t1", "2026-10-30T10:00:10Z"),
          _tool_result("t2", "2026-10-30T10:00:15Z"),
          _assistant("m3", _usage(inp=10), "2026-10-30T10:00:20Z", model="gpt-6.1-sol", content=tu("t3")),
          _assistant("m4", _usage(inp=10), "2026-10-30T10:00:30Z", model="gpt-6.1-sol")]
    rec = rp.run_record(str(_make_run(tmp_path, "rt", ev, {SOL_KEY: _mu(inp=40)}, num_turns=3,
                                      duration_ms=61500, duration_api_ms=42250)))
    assert rec["turns"] == {"num_turns": 3, "assistant_calls": 4}
    assert rec["model_time_s"] == 42.25
    assert rec["duration_s"] == 61.5
    assert rec["tool_time_s"] == 15.0
    assert rec["tool_time_sum_s"] == 20.0
    assert rec["tool_calls_unmatched"] == 1
    assert rec["time_range"] == {"start": "2026-10-30T10:00:00Z", "end": "2026-10-30T10:00:30Z"}


def test_unreadable_run_listed_and_scan_continues(rp, tmp_path):
    _one_run(tmp_path, "a-good")
    bad = _one_run(tmp_path, "b-bad")
    _one_run(tmp_path, "c-good")  # sorted after the bad run: the scan must get past it
    with open(bad / "stream.jsonl", "a") as f:
        f.write("[1, 2]\n")  # valid JSON, but not an event object
    rep = rp.scan(str(tmp_path))
    assert [u["run"] for u in rep["unreadable"]] == ["b-bad"]
    assert rep["unreadable"][0]["error"]
    assert [r["run"] for r in rep["runs"]] == ["a-good", "c-good"]


def _snapshot(root):
    """Every path under root with its bytes (None for a folder), to show nothing was added or changed."""
    return {str(p.relative_to(root)): (None if p.is_dir() else p.read_bytes()) for p in sorted(root.rglob("*"))}


def _assert_refused(rp, monkeypatch, capsys, results, out):
    before = _snapshot(results)
    code = _run_main(rp, monkeypatch, "--results", str(results), "--out", out)
    assert code not in (None, 0)
    assert capsys.readouterr().err.strip() != ""
    assert _snapshot(results) == before


@pytest.mark.parametrize("suffix", ["/", "/."])
def test_refuses_out_spelled_as_results_folder(rp, tmp_path, monkeypatch, capsys, suffix):
    # "res/" + ".json" is res/.json and "res/." + ".json" is res/..json: both land inside res.
    results = tmp_path / "res"
    _one_run(results, "run1")
    _assert_refused(rp, monkeypatch, capsys, results, str(results) + suffix)


def test_refuses_out_through_symlink_then_dotdot(rp, tmp_path, monkeypatch, capsys):
    # The kernel resolves L/.. as res/run1/.. = res; a lexical abspath collapses it to tmp_path.
    results = tmp_path / "res"
    _one_run(results, "run1")
    link = tmp_path / "L"
    link.symlink_to(results / "run1")
    _assert_refused(rp, monkeypatch, capsys, results, str(link) + "/../report")
