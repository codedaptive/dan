"""Gates for spend.py's carry pricing and the single price table in prices.py.

Expected rates are copied by hand from the "Per model" table of
/Users/bob/devlop/team-codeteam/design/Designer-Model/ledger/reports/how-to-call-models-2026-10-29.md
($ per 1M: input, cache hit), not read from prices.py, so a wrong PRICE row fails here. The Sol
rate above 272k comes from teams/moot.toml:26-28.

spend.py and agg.py import `prices` through a sys.path entry for their own directory, so the
module they share is sys.modules["prices"]; the tests load each file by path, as pytest puts
only tests/ on sys.path.
"""
import importlib.util
import json
import os
import subprocess
import sys

import pytest

# Real processes belong in the integration group.
integration = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration",
    reason="integration: real process; set CODETEAM_TEST_GROUP=integration",
)

ZONE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEND_PATH = os.path.join(ZONE, "spend.py")
AGG_PATH = os.path.join(ZONE, "agg.py")
PRICES_PATH = os.path.join(ZONE, "prices.py")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


spend = _load("spend_under_test", SPEND_PATH)


def _scan_one(tmp_path, model, inp, rd):
    """Scan a transcript of one assistant call with no cache writes (w5 = w1 = 0)."""
    line = {"type": "assistant", "timestamp": "2026-10-28T12:00:00Z",
            "message": {"id": "m1", "model": model,
                        "usage": {"input_tokens": inp, "cache_read_input_tokens": rd, "output_tokens": 10},
                        "content": []}}
    f = tmp_path / "s1.jsonl"
    f.write_text(json.dumps(line) + "\n")
    return spend.scan(str(f))


def _carry_sum(rec):
    carry = rec["calls"][0]["carry"]
    assert carry is not None
    return sum(carry.values())


def test_carry_prices_deepseek_flash(tmp_path):
    # 1000 in at .30 + 9000 cache read at .006 -> (300 + 54) / 1e6
    rec = _scan_one(tmp_path, "deepseek-flash(high)", 1000, 9000)
    assert _carry_sum(rec) == pytest.approx(3.54e-4)
    assert rec["floor"] == 10000


def test_carry_prices_glm(tmp_path):
    # 1000 in at 1.4
    rec = _scan_one(tmp_path, "glm-5.3", 1000, 0)
    assert _carry_sum(rec) == pytest.approx(1.4e-3)


def test_carry_unpriced_model_has_no_carry_and_no_floor(tmp_path):
    # A name outside MODEL_PRICE_KEY (and no fam() family word: opus, sonnet, haiku, fable, astra,
    # luna, sol) has no price: unpriced stays unpriced, never priced at zero.
    rec = _scan_one(tmp_path, "something-unknown", 1000, 9000)
    assert rec["calls"][0]["carry"] is None
    assert rec["floor"] == 0


def test_carry_prices_qwen_flash(tmp_path):
    # 1000 in at .15 + 9000 cache read at .03 -> (150 + 270) / 1e6
    rec = _scan_one(tmp_path, "qwen3.8-flash", 1000, 9000)
    assert _carry_sum(rec) == pytest.approx(4.2e-4)
    assert rec["floor"] == 10000


def test_carry_sol_long_context_tier(tmp_path):
    # Over 272k input Sol's input rate is 4: 300000 * 4 / 1e6
    rec = _scan_one(tmp_path, "gpt-6.1-sol", 300_000, 0)
    assert _carry_sum(rec) == pytest.approx(1.2)


def test_carry_sol_base_tier_at_boundary(tmp_path):
    # At 272000 exactly Sol stays on the base rate 2: 272000 * 2 / 1e6
    rec = _scan_one(tmp_path, "gpt-6.1-sol", 272_000, 0)
    assert _carry_sum(rec) == pytest.approx(0.544)


def test_carry_haiku_big_tier(tmp_path):
    # Over 100k prompt Haiku reads cache at .05: 200000 * .05 / 1e6
    rec = _scan_one(tmp_path, "claude-haiku-5-5", 0, 200_000)
    assert _carry_sum(rec) == pytest.approx(0.01)


def test_single_price_table():
    agg = _load("agg_under_test_single", AGG_PATH)
    prices = sys.modules.get("prices")
    assert prices is not None, "spend.py and agg.py must import the prices module"
    assert os.path.abspath(prices.__file__) == PRICES_PATH
    assert not hasattr(spend, "PRICE")
    assert spend.price_key is prices.price_key
    assert agg.PRICE is prices.PRICE


def test_fam_lives_in_prices():
    assert os.path.exists(PRICES_PATH), "prices.py does not exist"
    prices = _load("prices_under_test", PRICES_PATH)
    assert prices.fam("claude-opus-5-5") == "opus"
    assert prices.fam("gpt-6.1-sol") == "sol"
    assert prices.fam("deepseek-flash") is None


@integration
def test_modules_load_in_isolated_mode(tmp_path):
    # -I drops the script's directory and cwd from sys.path, so each module must add its own
    # directory before it imports prices.
    code = (
        "import importlib.util\n"
        "for n, p in ((\"spend_iso\", %r), (\"agg_iso\", %r)):\n"
        "    s = importlib.util.spec_from_file_location(n, p)\n"
        "    m = importlib.util.module_from_spec(s)\n"
        "    s.loader.exec_module(m)\n"
    ) % (SPEND_PATH, AGG_PATH)
    r = subprocess.run([sys.executable, "-I", "-c", code], cwd=str(tmp_path),
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
