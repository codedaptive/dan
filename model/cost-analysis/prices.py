"""prices.py: the zone's one price table and lookup, shared by spend.py (carry split), agg.py (call cost),
calibrate.py (run cost, through agg.price) and normcost2.py (call_usd).

Input, output and cache-hit rates for the 13 candidates come from the "Per model" table of
/Users/bob/devlop/team-codeteam/design/Designer-Model/ledger/reports/how-to-call-models-2026-10-29.md.
Sol's tier above 272k comes from teams/moot.toml:26-28; the cache-write slots are described at PRICE.
astra and fable are not candidates and are not in the report. A model with no price key is unpriced: callers count or skip it, never price it at zero."""
import os, re

# PRICE tuples: $ per 1M tokens as (input, 5m cache write, 1h cache write, cache read, output).
# The Claude rows (opus, sonnet, haiku) and sol/luna match the report's table of 2026-10-29 in input, output and
# cache read; astra and fable are not candidates; their rates are not in the report.
# The rows from "terra" on are the report's non-Claude candidates (how-to-call-models-2026-10-29.md, "Per model").
# Non-Claude providers cache prefixes automatically and report no cache writes (report, "Token counts and caching"),
# so their write counts are expected to be zero; the two write slots hold the input rate, so any write a transcript
# does report is priced as input. None of them has a long-context tier in the report, so none is given one.
# qwen3.8-max's cache hit is Model Studio's .40 (20% of input), which the report uses over AA's .25.
PRICE = {"opus": (4, 5, 8, .20, 20), "sonnet": (2, 2.5, 4, .10, 10),
         "haiku": (.10, .125, .20, .01, .50), "haiku_big": (.50, .625, 1.0, .05, 2.50),
         "sol": (2, 2, 2, .10, 10), "astra": (10, 10, 10, 1, 50), "luna": (.10, .10, .10, .01, .50), "fable": (10, 12.5, 20, .25, 50),
         "terra": (1, 1, 1, .05, 5),
         "deepseek-flash": (.30, .30, .30, .006, 1.20),
         "deepseek-v4-pro": (1.32, 1.32, 1.32, .044, 3.96),
         "glm-5.3": (1.4, 1.4, 1.4, .26, 4.4),
         "glm-5.3-flash": (.15, .15, .15, .03, .50),
         "qwen3.8-max": (2, 2, 2, .40, 6),
         "qwen3.8-flash": (.15, .15, .15, .03, .47),
         "grok-4.7": (2, 2, 2, .5, 6)}
# MiniLLM proxy name (as norm_model leaves it) -> PRICE key. The 13 candidates of SPEC-role-tuning.md, as named in
# the report's "Per model" table, plus grok-4.7-build, the name grok-4.7 is served as (report, "Per model").
# Every candidate has a price row; a name outside this map and outside fam()'s families is unpriced.
MODEL_PRICE_KEY = {"claude-opus-5-5": "opus", "claude-sonnet-5-5": "sonnet", "claude-haiku-5-5": "haiku",
                   "gpt-6.1-sol": "sol", "gpt-6.1-terra": "terra", "gpt-6-luna": "luna",
                   "deepseek-flash": "deepseek-flash", "deepseek-v4-pro": "deepseek-v4-pro",
                   "glm-5.3": "glm-5.3", "glm-5.3-flash": "glm-5.3-flash",
                   "qwen3.8-max": "qwen3.8-max", "qwen3.8-flash": "qwen3.8-flash",
                   "grok-4.7": "grok-4.7", "grok-4.7-build": "grok-4.7"}
HAIKU_BIG = int(os.environ.get("HAIKU_BIG", "100000"))  # Haiku 5.5 long-context rate above 100k prompt tokens: PRICE["haiku_big"], 5x the base rate (report, Haiku row: Anthropic pricing)
SOL_BIG = int(os.environ.get("SOL_BIG", "272000"))      # GPT-6.1 Sol: x2 input, x1.5 output above 272k (Bob 2026-10-25, teams/moot.toml:26-28: "above 272k Sol bills 2x input, 1.5x output"; the report's Sol row cites it as "moot.toml note")

def fam(m):
    m = (m or "").lower()
    for k in ("opus", "sonnet", "haiku", "fable", "astra", "luna", "sol"):
        if k in m: return k
    return None

def norm_model(model):
    """Transcript model string -> MiniLLM proxy name: lowercase, trimmed, without a "[1m]" window suffix or a
    trailing "(level)" effort suffix ("deepseek-flash(high)[1m]" -> "deepseek-flash"). Claude Code strips "[1m]"
    before sending, so transcripts should not carry it; it is dropped anyway so an agent-file name also resolves."""
    s = (model or "").strip().lower()
    if s.endswith("[1m]"): s = s[:-4].rstrip()
    s = re.sub(r"\([^()]*\)$", "", s).rstrip()
    return s

def price_key(fam, model):
    """PRICE key for a call: MODEL_PRICE_KEY's key when the model name is a known candidate; otherwise the
    substring family fam (from fam()), if PRICE has it; otherwise None (not priced)."""
    m = norm_model(model)
    if m in MODEL_PRICE_KEY: return MODEL_PRICE_KEY[m]
    return fam if fam in PRICE else None

def price(key, prompt):
    """Rate tuple for a call of `prompt` tokens: Haiku above HAIKU_BIG and Sol above SOL_BIG use their
    long-context rates."""
    if key == "haiku" and prompt > HAIKU_BIG: return PRICE["haiku_big"]
    # Sol above SOL_BIG: every input-side rate x2 (cache read included), output x1.5 (teams/moot.toml:28).
    if key == "sol" and prompt > SOL_BIG: return (4, 4, 4, .20, 15)
    return PRICE[key]
