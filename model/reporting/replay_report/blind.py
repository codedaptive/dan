"""The blind pack for Designer-Model's blind read, and its key.

Each run with an answer becomes one entry under a shuffled id B01..Bnn. The entry's own fields are only the case and
the extracted verdict; then comes the final message with the strings redact() knows replaced by "[redacted]". What
redact() does not know survives in that text: a turn count, a cost not written with `$`, or an effort label that
is an ordinary word ("high") outside an effort context. Model names are redacted twice over: each run's own model
string, and any model family name with its version (FAMILY_RE), so a reviewer naming another model is caught too.
Timestamps, wall-clock times ("at 02:29", "10-30 02:43") and dates are redacted; code locations (`sink.rs:12:34`)
are not. The id -> run id mapping is returned separately as the key.
Ids come from random.Random(seed).shuffle of the runs sorted by run id, so the same seed and runs give the same
pack whatever order the runs are passed in.
"""
from __future__ import annotations

import random
import re

from .runs import Run
from .score import RunScore

REDACTED = "[redacted]"

# Any run id the harness writes (rr-<case>-<stamp>-<hex>), including ids of runs outside this round.
RUN_ID_RE = re.compile(r"\brr-[\w-]*?\d{8}T\d{6}Z(?:-[0-9a-f]+)?")
# The harness's paths: run roots /private/tmp/rr-<case>-<stamp>-<hex>/..., results folders
# /private/tmp/rr-results/<run id>/..., and scratch dirs /private/tmp/rrt-<hex>.
# /tmp is a symlink to /private/tmp on macOS, so both spellings are caught.
RUN_PATH_RE = re.compile(r"(?:/private)?/tmp/rr[^\s`)]*")
# Model family names, so a reviewer that names itself in its final message does not un-blind its entry. Two kinds:
# - claude|gpt|opus|sonnet|haiku|codex|gemini|deepseek|glm|qwen|grok at the start of a word, with whatever suffix
#   is joined to it (claude-opus-5-5[1m], gpt-6.1-sol(max), qwen3.8-max, grok-4.7-build). A dot is taken only
#   before another word character, so a sentence's full stop survives.
# - sol|terra|luna only as whole words, so "solution", "console", "Terraform" and "lunar" survive.
# Either kind also takes what follows it after a space, tab or hyphen, as long as that is a version (a token
# starting with a digit or v+digit: 4.7, 5.3, 6, V4, 3.8) or one of the variant words flash|max|pro|build
# ("Grok 4.7", "DeepSeek V4 Pro", "GLM 5.3 Flash", "Sol 6.1", "Terra-6.1"). Ordinary following words are not
# taken: "Opus found the high road" loses only "Opus". A display name such as "Claude Opus 5.5" or "GPT-6.1 Sol"
# is two adjacent matches.
_FAMILY_TAIL = r"(?:[ \t-](?:v?\d(?:[\w()\[\]-]|\.(?=\w))*|(?:flash|max|pro|build)\b))*"
FAMILY_RE = re.compile(
    r"\b(?:(?:claude|gpt|opus|sonnet|haiku|codex|gemini|deepseek|glm|qwen|grok)(?:[\w()\[\]-]|\.(?=\w))*"
    r"|(?:sol|terra|luna)\b)" + _FAMILY_TAIL, re.I)
# Times place a run in the round's schedule, and the schedule tells which setup ran when: ISO timestamps (the
# form the stream and the pricing file use) and the run-id stamp YYYYMMDDTHHMMSSZ. A dollar amount is the run's
# cost, which differs by model.
ISO_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(\.\d+)?Z?")
STAMP_RE = re.compile(r"\d{8}T\d{6}Z")
DOLLAR_RE = re.compile(r"\$\d[\d,]*(\.\d+)?")
# Wall-clock times ("FAIL at 02:29 already recorded"), an MM-DD date right before one ("10-30 02:43") and bare
# ISO dates tie an entry to its launch time the same way. The clock pattern refuses a colon, dot or word
# character before it and a digit or colon after it, so code locations (`sink.rs:12:34`, `a.rs`:195,
# File.swift:65–66) are left whole.
CLOCK = r"(?<![\w:.])(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?![\d:])"
CLOCK_RE = re.compile(rf"(?:(?<![\w-])\d{{2}}-\d{{2}}\s+)?{CLOCK}")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
# A fingerprint is a sha256 hex digest; a run's text may quote it whole or by a prefix of 8 or more characters
# (the setup label shows 8). Only hex runs that are a prefix of a known fingerprint are redacted, so commit
# shas in the review text survive.
HEX_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{8,}(?![0-9a-fA-F])")
# Effort labels that are ordinary words ("high", "max") are redacted only in an effort context; any other label
# (e.g. "xhigh") names the setup wherever it appears, so it is redacted as a bare word too.
COMMON_WORDS = {"low", "medium", "high", "max", "min", "none", "default", "auto"}


def _base_name(model: str) -> str:
    """The model without its `(...)` and `[...]` parts, e.g. gpt-6.1-sol(xhigh)[1m] -> gpt-6.1-sol: the form a
    reviewer uses when it names its own model."""
    return re.sub(r"\([^)]*\)|\[[^\]]*\]", "", model)


def redact(text: str, runs: list[Run], forbidden_extra: list[str] | tuple[str, ...] = ()) -> str:
    """text with run ids, stamps, fingerprints, run paths, model names, effort labels in context, ISO timestamps,
    wall-clock times (with an MM-DD date just before one), ISO dates, dollar amounts and the forbidden_extra
    strings replaced by "[redacted]". Code locations such as `sink.rs:12:34` are not touched."""
    def sub_literal(t: str, s: str) -> str:
        return re.sub(re.escape(s), REDACTED, t, flags=re.I) if s else t

    t = RUN_PATH_RE.sub(REDACTED, text)
    for r in runs:
        t = sub_literal(t, r.run_id)
    t = RUN_ID_RE.sub(REDACTED, t)
    fps = [r.fingerprint.lower() for r in runs if r.fingerprint and r.fingerprint != "?"]
    for fp in fps:
        t = sub_literal(t, fp)
    t = HEX_RE.sub(lambda m: REDACTED if any(fp.startswith(m.group(0).lower()) for fp in fps) else m.group(0), t)
    models = sorted({m for r in runs if r.model and r.model != "?" for m in (r.model, _base_name(r.model))},
                    key=len, reverse=True)
    for m in models:
        t = sub_literal(t, m)
    t = FAMILY_RE.sub(REDACTED, t)
    for label in sorted({r.effort_label for r in runs if r.effort_label and r.effort_label != "?"}, key=len,
                        reverse=True):
        e = re.escape(label)
        t = re.sub(rf"--effort[ =]{e}\b|\({e}\)|\b{e}\s+effort\b|\beffort\W{{0,3}}{e}\b", REDACTED, t, flags=re.I)
        if label.lower() not in COMMON_WORDS:
            t = re.sub(rf"\b{e}\b", REDACTED, t, flags=re.I)
    t = ISO_RE.sub(REDACTED, t)
    t = STAMP_RE.sub(REDACTED, t)
    t = CLOCK_RE.sub(REDACTED, t)
    t = DATE_RE.sub(REDACTED, t)
    t = DOLLAR_RE.sub(REDACTED, t)
    for s in forbidden_extra:
        t = sub_literal(t, s)
    return t


def build_blind_pack(scores: list[RunScore], seed: int, *,
                     forbidden_extra: list[str] | tuple[str, ...] = ()) -> tuple[str, dict]:
    ordered = sorted(scores, key=lambda s: s.run.run_id)
    random.Random(seed).shuffle(ordered)
    runs = [s.run for s in ordered]
    ids = {f"B{i:02d}": s.run.run_id for i, s in enumerate(ordered, 1)}
    out = ["# Blind pack", "",
           "Each entry is one reviewer run: its case, the verdict read from its final message, and the final "
           "message with identifying strings replaced by [redacted].", ""]
    for bid, s in zip(ids, ordered):
        out += [f"## {bid}", "", f"- case: {s.run.case}", f"- verdict: {s.verdict}", "", "### Final message", "",
                redact(s.run.final_text, runs, forbidden_extra).rstrip(), ""]
    return "\n".join(out), {"seed": seed, "ids": ids}
