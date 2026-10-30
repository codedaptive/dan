"""Gates for agg.py's candidate-model pricing.

Expected rates are copied by hand from the "Per model" table of
/Users/bob/devlop/team-codeteam/design/Designer-Model/ledger/reports/how-to-call-models-2026-10-29.md
($ per 1M: input, output, cache hit), not read from prices.py (agg.PRICE is prices.PRICE), so a wrong PRICE row fails here.
"""
import importlib.util
import json
import os
import pickle

import pytest

AGG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agg.py")


def _load():
    spec = importlib.util.spec_from_file_location("agg_under_test", AGG_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


agg = _load()

# name -> (input, output, cache read, is_claude), from the report table.
REPORT = {
    "claude-opus-5-5": (4, 20, .2, True),
    "claude-sonnet-5-5": (2, 10, .1, True),
    "claude-haiku-5-5": (.1, .5, .01, True),
    "gpt-6.1-sol": (2, 10, .1, False),
    "gpt-6.1-terra": (1, 5, .05, False),
    "gpt-6-luna": (.1, .5, .01, False),
    "deepseek-flash": (.30, 1.20, .006, False),
    "deepseek-v4-pro": (1.32, 3.96, .044, False),
    "glm-5.3": (1.4, 4.4, .26, False),
    "glm-5.3-flash": (.15, .50, .03, False),
    "qwen3.8-max": (2, 6, .40, False),
    "qwen3.8-flash": (.15, .47, .03, False),
    "grok-4.7": (2, 6, .5, False),
}


@pytest.mark.parametrize("name", sorted(REPORT))
def test_each_priced_candidate_matches_report(name):
    inp, out, rd, claude = REPORT[name]
    key = agg.price_key(None, name)
    assert key is not None
    p = agg.price(key, 1000)
    assert (p[0], p[4], p[3]) == (inp, out, rd)
    if not claude:
        assert p[1] == inp and p[2] == inp


@pytest.mark.parametrize("raw,key", [
    ("gpt-6.1-sol(xhigh)", "sol"),
    ("deepseek-flash(high)[1m]", "deepseek-flash"),
    ("GLM-5.3-Flash", "glm-5.3-flash"),
    ("grok-4.7-build", "grok-4.7"),
    ("  glm-5.3(low)[1m] ", "glm-5.3"),
])
def test_suffixed_and_cased_names(raw, key):
    assert agg.price_key(None, raw) == key


def test_norm_model_none_is_empty():
    assert agg.norm_model(None) == ""


def test_sol_long_context_tier():
    assert agg.price("sol", 272_001) == (4, 4, 4, .20, 15)
    assert agg.price("sol", 272_000) == agg.PRICE["sol"]


def test_haiku_big_tier():
    assert agg.price("haiku", 100_001) == (.50, .625, 1.0, .05, 2.50)
    assert agg.price("haiku", 100_000) == (.10, .125, .20, .01, .50)


def test_family_fallback_and_unknown():
    assert agg.price_key("opus", "claude-opus-4-1") == "opus"
    assert agg.price_key(None, "something-unknown") is None


def test_unknown_name_is_unpriced_and_qwen_flash_is_priced():
    # A name outside MODEL_PRICE_KEY whose fam() family is not in PRICE stays unpriced (None), never priced at zero.
    assert agg.price_key(None, "something-unknown") is None
    assert agg.price_key(None, "qwen3.8-flash") == "qwen3.8-flash"


def _call(cid, fam, model, inp, rd, out, t):
    return dict(id=cid, fam=fam, model=model, inp=inp, w5=0, w1=0, rd=rd, out=out, eff="high", t=t,
                acts=["edit"], trig="user", carry=None, turn=1)


def test_main_prices_candidates_and_counts_unpriced(tmp_path, monkeypatch):
    t = agg.T("2026-10-28T12:00")  # after PROXY_START, so proxy_compare carries every priced call
    rec = dict(file=agg.P + "/-Users-bob-scratch-candidate-prices/s1.jsonl",
               calls=[_call("q1", None, "something-unknown", 1234, 567, 89, t),
                      # 2M in, 5M cache read, 1M out at .30 / .006 / 1.20 -> 0.60 + 0.03 + 1.20 = 1.83 usd
                      _call("d1", None, "deepseek-flash(high)", 2_000_000, 5_000_000, 1_000_000, t + 1),
                      _call("o1", "opus", "claude-opus-5-5", 1000, 0, 100, t + 2)],
               floor=None, compactions=[], res=None, t0=t, t1=t + 60, commits=0, spawns=0,
               first_prompt="", last_text="")
    pickle.dump([rec], open(tmp_path / "calls.pkl", "wb"))
    monkeypatch.setattr(agg, "HERE", str(tmp_path))
    agg.main()
    out = json.load(open(tmp_path / "spend.json"))

    assert out["unpriced"]["something-unknown"] == dict(calls=1, inp=1234, w5=0, w1=0, rd=567, out=89)

    assert out["proxy_compare"]["deepseek-flash"]["usd"] == pytest.approx(1.83)
    assert out["proxy_compare"]["deepseek-flash"]["calls"] == 1
    rme = [v for k, v in out["by_role_model_effort"].items() if k.split(" | ")[2] == "deepseek-flash"]
    assert len(rme) == 1 and rme[0]["usd"] == pytest.approx(1.83)
    assert out["proxy_compare"]["opus"]["calls"] == 1
    assert "something-unknown" not in out["proxy_compare"]

    # Role tables are keyed by the record's (team, role), never by the call's price key.
    a = agg.attribute(rec["file"])
    role_key = a["team"] + " | " + a["role"]
    # deepseek-flash 1.83 (above) + opus 1000 in at 4 + 100 out at 20 -> 0.004 + 0.002 = 0.006; something-unknown is unpriced.
    # spend.json rounds usd to 2 places, so 1.836 is written as 1.84.
    assert list(out["by_role"]) == [role_key]
    assert out["by_role"][role_key]["usd"] == pytest.approx(1.836, abs=0.005)
    assert out["by_role"][role_key]["calls"] == 2
    assert list(out["run_stats"]) == [role_key]
