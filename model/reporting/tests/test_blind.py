"""blind.build_blind_pack: redaction, seeded ids, and a key kept out of the pack."""
import random
import re

import pytest

from conftest import FP_A, FP_B, MODEL_A, MODEL_B, run_id
from replay_report.blind import build_blind_pack, redact
from replay_report.runs import Run, load_runs
from replay_report.score import score_run

RUNS = [
    # (run id, case, model, fingerprint, effort label, ISO start of the stamp)
    (run_id("cr-01", "20261030T071407Z", "32d367"), "cr-01", MODEL_A, FP_A, "xhigh", "2026-10-30T07:14:07Z"),
    (run_id("cr-02", "20261030T081500Z", "a1b2c3"), "cr-02", MODEL_B, FP_B, "max", "2026-10-30T08:15:00Z"),
    (run_id("cr-01", "20261030T091000Z", "0f0f0f"), "cr-01", MODEL_B, FP_B, "max", "2026-10-30T09:10:00Z"),
    (run_id("cr-02", "20261030T101112Z", "777777"), "cr-02", MODEL_A, FP_A, "xhigh", "2026-10-30T10:11:12Z"),
]
BASE_NAMES = ["claude-opus-5-5", "gpt-6.1-sol"]
NEUTRAL = "The parser drops the trailing token."
ANSWERS = {"cr-01": {"expected_verdict": "FAIL", "defects": []}, "cr-02": {"expected_verdict": "PASS", "defects": []}}


def _text(rid, model, fp, effort, iso):
    base = model.split("[")[0].split("(")[0]
    return (f"**VERDICT: FAIL**\n\nRun {rid} reviewed by {model} ({base}), I am claude, at ({effort}) "
            f"with --effort {effort}.\n\n"
            f"### F1 — trailing token\n**Severity:** high\n\n{NEUTRAL} See "
            f"`/private/tmp/{rid}/wt/zone/src/parser.rs:625` (fingerprint {fp}, short {fp[:8]}).\n"
            f"Started {iso}; this review cost $1.81 so far. SECRETWORD here.\n")


@pytest.fixture
def scores(make_run, runs_dir):
    for rid, case, model, fp, effort, iso in RUNS:
        make_run(rid, case=case, final_text=_text(rid, model, fp, effort, iso), model=model, fingerprint=fp,
                 effort_label=effort)
    return [score_run(r, ANSWERS[r.case]) for r in load_runs(runs_dir).normal]


def test_pack_contains_no_identifying_strings(scores):
    pack, key = build_blind_pack(scores, 7, forbidden_extra=["SECRETWORD"])
    forbidden = ["claude", "gpt-", "xhigh", "(max)", "1.81", "SECRETWORD", *BASE_NAMES]
    for rid, _case, model, fp, _effort, iso in RUNS:
        stamp = rid.split("-")[3]
        forbidden += [rid, stamp, fp, fp[:8], model, iso]
    low = pack.lower()
    leaked = [s for s in forbidden if s.lower() in low]
    assert leaked == []
    for rid in key["ids"].values():
        assert rid not in pack


def test_pack_keeps_the_review_text_case_and_verdict(scores):
    pack, _ = build_blind_pack(scores, 7)
    assert NEUTRAL in pack
    assert "cr-01" in pack and "cr-02" in pack
    assert "FAIL" in pack


def test_key_shape_and_ids_in_order(scores):
    pack, key = build_blind_pack(scores, 3)
    assert key["seed"] == 3
    assert sorted(key["ids"]) == ["B01", "B02", "B03", "B04"]
    assert sorted(key["ids"].values()) == sorted(r[0] for r in RUNS)
    positions = [pack.index(b) for b in ["B01", "B02", "B03", "B04"]]
    assert positions == sorted(positions)


def test_ids_follow_seeded_shuffle_of_sorted_runs(scores):
    _, key = build_blind_pack(scores, 11)
    ordered = sorted(scores, key=lambda s: s.run.run_id)
    random.Random(11).shuffle(ordered)
    assert [key["ids"][f"B{i:02d}"] for i in range(1, 5)] == [s.run.run_id for s in ordered]


def test_same_seed_same_pack_regardless_of_input_order(scores):
    pack1, key1 = build_blind_pack(scores, 5)
    pack2, key2 = build_blind_pack(list(reversed(scores)), 5)
    assert pack1 == pack2
    assert key1 == key2


def test_different_seed_different_order(scores):
    _, key0 = build_blind_pack(scores, 0)
    others = [build_blind_pack(scores, s)[1]["ids"] for s in range(1, 10)]
    assert any(ids != key0["ids"] for ids in others)


def test_clock_times_and_dates_redacted_code_locations_kept(make_run, runs_dir):
    rid = run_id("cr-03", "20261030T121314Z", "abcdef")
    text = ("**VERDICT: FAIL**\n\nzone-test: FAIL at 02:29 already recorded. Then PASS 10-30 02:43 matches, "
            "run on 2026-10-30.\n\n### F1 — x\n**Severity:** high\n\nSee sink.rs:12:34, `a.rs`:195 and "
            "File.swift:65–66.\n")
    make_run(rid, case="cr-03", final_text=text)
    scores = [score_run(r, {"expected_verdict": "FAIL", "defects": []}) for r in load_runs(runs_dir).normal]
    pack, _ = build_blind_pack(scores, 0)
    for s in ["02:29", "02:43", "10-30", "2026-10-30"]:
        assert s not in pack
    for s in ["sink.rs:12:34", "`a.rs`:195", "File.swift:65–66"]:
        assert s in pack


# A reviewer that names a model in its final message must not un-blind its entry. The tests below that pass
# runs=[] check FAMILY_RE and the sweep that folds adjacent model markers (MODEL_TAIL_RE); the literal-hit tests
# pass a run whose model or base name is a prefix of the name in the text, so the sweep must take what follows the
# literal hit.
FAMILY_WORDS = (r"\b(?:claude|gpt|opus|sonnet|haiku|codex|gemini|deepseek|glm|qwen|grok|sol|terra|luna"
                r"|flash|max|pro|build|mini|turbo|lite|plus|air|nano|ultra)")


def _leaks(out):
    """Family words and version numbers left in out once the [redacted] markers are taken out."""
    rest = out.replace("[redacted]", " ")
    return re.findall(FAMILY_WORDS + r"|\d", rest, flags=re.I)


def test_kong_probe_names_every_family_and_keeps_the_sentence():
    out = redact("As DeepSeek Flash / GLM 5.3 / Qwen3.8 Max / Qwen / Grok 4.7 / Sol 6.1 / Terra, I find FAIL.",
                 runs=[])
    for w in ["deepseek", "flash", "glm", "5.3", "qwen", "3.8", "max", "grok", "4.7", "sol", "6.1", "terra"]:
        assert not re.search(rf"\b{re.escape(w)}\b", out, flags=re.I), (w, out)
    assert "I find FAIL." in out


ROSTER_NAMES = [
    # MiniLLM names (RULINGS R5) ...
    "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "gpt-6.1-sol", "gpt-6.1-terra", "gpt-6-luna",
    "grok-4.7", "grok-4.7-build", "glm-5.3-flash", "deepseek-flash", "deepseek-v4-pro", "glm-5.3", "qwen3.8-max",
    "qwen3.8-flash",
    # ... and their display spellings, plus the GPT variants named on their own.
    "Claude Opus 5.5", "Claude Sonnet 5.5", "Claude Haiku 5.5", "GPT-6.1 Sol", "GPT-6.1 Terra", "GPT-6 Luna",
    "Grok 4.7", "GLM 5.3 Flash", "DeepSeek Flash", "DeepSeek V4 Pro", "GLM 5.3", "Qwen3.8 Max", "Qwen3.8 Flash",
    "Sol 6.1", "Terra 6.1", "Luna 6", "Terra-6.1",
]


@pytest.mark.parametrize("name", ROSTER_NAMES)
def test_roster_model_name_is_redacted(name):
    out = redact(f"Reviewed as {name}, I find FAIL in the parser.", runs=[])
    assert _leaks(out) == [], out
    assert out.startswith("Reviewed as [redacted]") and out.endswith(", I find FAIL in the parser."), out


def test_ordinary_words_and_code_locations_survive():
    text = ("The solution: the console Terraform plan, a lunar maximum, sink.rs:12:34, the high road. "
            "Opus found the high road at sink.rs:12:34.")
    out = redact(text, runs=[])
    for s in ["solution", "console", "Terraform", "lunar", "maximum", "sink.rs:12:34", "the high road"]:
        assert out.count(s) == text.count(s), (s, out)
    assert "[redacted] found the high road" in out


def _run_with_model(model):
    return Run(run_id="rr-cr-09-20261030T000000Z-abc", case="cr-09", effort_label="?", fingerprint="?",
               status="normal", returncode=0, elapsed_s=None, model=model, final_text="", num_turns=None,
               started=None)


LITERAL_PREFIX_CASES = [
    # (name in the text, the run's model: the model or its base name matches the start of the name, so the literal
    # pass may leave a tail behind)
    ("GLM-5.3-Flash", "glm-5.3"),
    ("DeepSeek Flash", "deepseek"),
    ("deepseek-flash(high)[1m]", "deepseek-flash(high)[1m]"),
    ("deepseek-flash-max", "deepseek-flash(high)[1m]"),
    ("Qwen3.8 Max", "qwen3.8"),
    ("gpt-6.1-sol-turbo", "gpt-6.1-sol(max)"),
]


@pytest.mark.parametrize("name,model", LITERAL_PREFIX_CASES)
def test_literal_model_hit_takes_its_tail(name, model):
    out = redact(name, runs=[_run_with_model(model)])
    assert out == "[redacted]", out
    assert _leaks(out) == [], out


def test_literal_hit_keeps_the_surrounding_sentence():
    out = redact("I am GLM-5.3-Flash. Done.", runs=[_run_with_model("glm-5.3")])
    assert out == "I am [redacted]. Done.", out


@pytest.mark.parametrize("name", ["Gemini 3 Pro Mini", "Gemini 3.1 Flash-Lite", "Grok 4.7 Air", "Sol 6.1 (high)[1m]",
                                  "GLM 5.3 Flash (high)"])
def test_family_name_with_variant_words_and_suffix_groups(name):
    out = redact(name, runs=[])
    assert out == "[redacted]", out


def test_prose_after_a_family_word_survives():
    out = redact("Opus (the reviewer) said plus one", runs=[])
    assert out == "[redacted] (the reviewer) said plus one", out
    assert redact("the air is lite", runs=[]) == "the air is lite"


@pytest.mark.parametrize("text,want", [
    ("Run rr-cr-09-20261030T000000Z-abc 3 files changed.", "Run [redacted] 3 files changed."),
    ("See /private/tmp/rr-cr-09-x/wt 3 files changed.", "See [redacted] 3 files changed."),
])
def test_tail_sweep_extends_only_model_name_markers(text, want):
    assert redact(text, runs=[_run_with_model("glm-5.3")]) == want


def test_display_name_folds_into_one_marker():
    assert redact("Claude Opus 5.5", runs=[]) == "[redacted]"
    assert redact("As GPT-6.1 Sol, FAIL.", runs=[]) == "As [redacted], FAIL."


def test_model_with_empty_base_name_marks_nothing():
    # "(x)" has an empty base name; an empty pattern would match between every character.
    assert redact("ordinary text", runs=[_run_with_model("(x)")]) == "ordinary text"


def test_literal_hit_mid_token_takes_the_joined_rest():
    # The run's model stops inside the token ("qwen" in "Qwen3.8", "glm-5" in "GLM-5.3"), so the rest is joined
    # to the marker with no space or hyphen before it.
    assert redact("Qwen3.8 Max", runs=[_run_with_model("qwen")]) == "[redacted]"
    assert redact("I am GLM-5.3-Flash. Done.", runs=[_run_with_model("glm-5")]) == "I am [redacted]. Done."
