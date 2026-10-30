"""Contract tests for calibrate.main() with candidate and unknown models.

Drives the real entry point on a small calls.pkl in tmp_path. Each call is priced through
prices.price_key(fam, model): a candidate model (deepseek-flash) gets its own row with plan "api"; a Claude family
(opus) keeps its row and plan; a call with no price key is left out of its run and counted on the UNPRICED line,
printed after "rows N" and written into effort-curve.txt. Expected dollars are written by hand from the rates named
in the comments, not computed from prices.PRICE.
"""
import csv
import importlib.util
import os
import pickle

import pytest

ZONE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CALIBRATE = os.path.join(ZONE, "calibrate.py")
PRICES_PY = os.path.join(ZONE, "prices.py")
UNPRICED = "UNPRICED (calls with no price key, left out of every run): "


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PRICES = _load("prices_candidates_under_test", PRICES_PY)


@pytest.fixture
def calibrate():
    return _load("calibrate_candidates_under_test", CALIBRATE)


def _call(cal, cid, model, offset_s, inp=100_000, rd=1_000_000, out=50_000):
    return dict(id=cid, t=cal.agg.T("2026-10-28T12:00") + offset_s, fam=PRICES.fam(model),
                model=model, eff="high", inp=inp, w5=0, w1=0, rd=rd, out=out)


def _run(cal, tmp_path, monkeypatch, recs):
    with open(tmp_path / "calls.pkl", "wb") as f:
        pickle.dump(recs, f)
    monkeypatch.setattr(cal, "HERE", str(tmp_path))
    monkeypatch.setattr(cal, "handbacks", lambda: {})
    monkeypatch.setattr(cal, "bench", lambda: ({}, {}))
    monkeypatch.setattr(cal.agg, "attribute", lambda f: dict(team="aimodel", agent="change-reviewer", agent_eff=None))
    cal.main()
    rows = list(csv.DictReader(open(tmp_path / "calibration.csv")))
    curve = (tmp_path / "effort-curve.txt").read_text()
    return rows, curve


def _rec(n, calls):
    return dict(file=f"/x/sess/subagents/agent-{n}.jsonl", calls=calls, last_text="")


def test_candidate_row_and_unpriced_line(calibrate, tmp_path, monkeypatch, capsys):
    recs = []
    for n in range(3):
        recs.append(_rec(n, [
            _call(calibrate, f"ds-{n}-a", "deepseek-flash(high)", n * 3600 + 0),
            _call(calibrate, f"ds-{n}-b", "deepseek-flash(high)", n * 3600 + 60),
            _call(calibrate, f"mm-{n}", "mystery-model-9", n * 3600 + 120),
        ]))
    for n in range(3, 6):
        recs.append(_rec(n, [
            _call(calibrate, f"op-{n}-a", "claude-opus-5-5", n * 3600 + 0),
            _call(calibrate, f"op-{n}-b", "claude-opus-5-5", n * 3600 + 60),
        ]))
    # Repeats mm-0's id: deduped through `seen`, so mystery-model-9 counts 3, not 4.
    recs.append(_rec(6, [_call(calibrate, "mm-0", "mystery-model-9", 6 * 3600)]))

    rows, curve = _run(calibrate, tmp_path, monkeypatch, recs)
    out = capsys.readouterr().out

    ds = [r for r in rows if r["model"] == "deepseek-flash"]
    assert len(ds) == 1, f"no single deepseek-flash row in calibration.csv: {[r['model'] for r in rows]}"
    ds = ds[0]
    assert ds["plan"] == "api"
    assert int(ds["runs"]) == 3
    # deepseek-flash rates ($ per 1M): input .30, cache read .006, output 1.20.
    # 2 calls * (100000*.30 + 1000000*.006 + 50000*1.20) / 1e6 = 0.192; the mystery call is not priced at zero
    # into the run, it is left out (calls_per_run 2).
    assert float(ds["usd_per_run"]) == 0.192
    assert float(ds["calls_per_run"]) == 2

    op = [r for r in rows if r["model"] == "opus"]
    assert len(op) == 1, f"no single opus row in calibration.csv: {[r['model'] for r in rows]}"
    op = op[0]
    assert op["plan"] == "claude-max/team"
    assert int(op["runs"]) == 3
    # opus rates ($ per 1M): input 4, cache read .20, output 20.
    # 2 * (100000*4 + 1000000*.20 + 50000*20) / 1e6 = 3.2.
    assert float(op["usd_per_run"]) == 3.2

    line = UNPRICED + "mystery-model-9 3"
    lines = out.splitlines()
    assert line in lines, f"stdout has no UNPRICED line: {out!r}"
    rows_i = next(i for i, l in enumerate(lines) if l.startswith("rows "))
    assert lines.index(line) > rows_i, "UNPRICED line must follow the 'rows N' line"
    assert line in curve.splitlines(), "effort-curve.txt has no UNPRICED line"


def test_unpriced_none_line(calibrate, tmp_path, monkeypatch, capsys):
    recs = [_rec(n, [
        _call(calibrate, f"op-{n}-a", "claude-opus-5-5", n * 3600 + 0),
        _call(calibrate, f"op-{n}-b", "claude-opus-5-5", n * 3600 + 60),
    ]) for n in range(3)]

    rows, curve = _run(calibrate, tmp_path, monkeypatch, recs)
    out = capsys.readouterr().out

    line = UNPRICED + "none"
    assert line in out.splitlines(), f"stdout has no UNPRICED none line: {out!r}"
    assert line in curve.splitlines(), "effort-curve.txt has no UNPRICED none line"
