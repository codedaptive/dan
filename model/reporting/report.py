#!/usr/bin/env python3
"""replay-report CLI: one role-tuning round's reviewer-replay runs -> report, blind pack and blind key.

    python3 model/reporting/report.py [--runs DIR] [--answers PATH] [--pricing FILE] [--scores DIR]
                                      --out DIR --pack-out DIR [--round NAME] [--seed N]

Writes <out>/report-<round>.md and <out>/blind-key-<round>.json, and <pack-out>/blind-pack-<round>.md alone, so
the blind reader can be given a folder that holds only the pack; prints the three paths. Every input is read-only.
Defects found come from Designer-Model's blind scorer output (--scores, replay_report/scorer.py); without it, or
for a run it has not scored, the run shows "not yet scored" and is left out of defects-found means.
Refused with exit 2 before anything is written: a --round that is not a plain name (the whole value matching
[A-Za-z0-9][A-Za-z0-9._-]*, no ".."); an --out that is the runs dir or inside it; a --pack-out that is --out or
inside it, or inside the runs dir; an --out inside --pack-out (all by file identity, so symlinks and case-variant
spellings count); a --pack-out that exists and holds anything but blind-pack-<round>.md (any other file or folder,
hidden ones included; a missing or empty folder, or one holding only that pack as a regular file, is accepted;
a folder, symlink or anything else named blind-pack-<round>.md is refused); a folder in --out at
report-<round>.md or blind-key-<round>.json; an input that cannot be read (answers, pricing, the scorer's
blind-key.csv). Each output is written to a temp file and renamed onto its name, so a symlink already at an
--out name is replaced, not written through. Runs whose case has no answer are listed as excluded ("no answer for case").
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import re
import shlex
import stat
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from replay_report.blind import build_blind_pack
from replay_report.pricing import load_pricing
from replay_report.render import render_report
from replay_report.runs import load_runs
from replay_report.score import aggregate, score_run
from replay_report.scorer import join_scores, read_blind_key

# report.py sits at <repo>/model/reporting/report.py; the default answers file is resolved from there so the
# CLI works from any working directory.
REPO = Path(__file__).resolve().parents[2]
# The harness writes live results to /private/tmp/rr-results/<run id>/ (model/benchmarks/reviewer-replay/README.md).
DEFAULT_RUNS = "/private/tmp/rr-results"
DEFAULT_ANSWERS = REPO / "model" / "benchmarks" / "reviewer-replay" / "answers" / "answers.json"


# --round is put into file names; a plain name with no "/" and no ".." cannot escape --out. Checked with
# fullmatch: `$` alone would also accept a name ending in "\n".
ROUND_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _split_existing(path: str) -> tuple[str, list[str]]:
    """(deepest existing ancestor of path, the components below it). realpath first, so symlinks in the existing
    part and ".." are resolved."""
    p = os.path.realpath(path)
    tail: list[str] = []
    while not os.path.exists(p):
        parent, name = os.path.split(p)
        if parent == p:
            break
        tail.insert(0, name)
        p = parent
    return p, tail


def _inside(path: str, root: str) -> bool:
    """Whether path is root or lies under it, decided by file identity rather than spelling. root may not exist
    yet (--out and --pack-out are created on write): it is taken as its deepest existing ancestor plus the
    components below. Each existing ancestor of path (symlinks and ".." resolved by realpath) is compared with
    that ancestor by os.path.samefile, so a case-variant spelling on a case-insensitive volume (APFS), a symlink
    or an equal path are all caught; the components that do not exist yet are compared case-folded, which on a
    case-sensitive volume refuses a case-variant pair that would be two folders (a refusal, never a write)."""
    rbase, rtail = _split_existing(root)
    rfold = [c.casefold() for c in rtail]
    p = os.path.realpath(path)
    below: list[str] = []
    while True:
        if (os.path.exists(p) and os.path.samefile(p, rbase)
                and [c.casefold() for c in below[:len(rfold)]] == rfold):
            return True
        parent, name = os.path.split(p)
        if parent == p:
            return False
        below.insert(0, name)
        p = parent


def _write(path: Path, text: str) -> None:
    """Write via a temp file in the same folder, then os.replace onto path: an existing symlink at path is
    replaced, never written through (it could point at a run's input)."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _refusal(args: argparse.Namespace) -> str | None:
    """Why the output folders are refused, or None. The pack folder must hold the pack alone: the
    report beside it names runs by case and verdict, and the key maps blind ids to runs. So a --pack-out that
    already exists must be a folder that is empty or holds only blind-pack-<round>.md as a regular file (a re-run
    of the same round); any other entry, hidden ones included (an earlier round's key or report, a stray file or
    folder), or a non-regular entry at the pack's name, is refused rather than handed to the blind reader beside
    the pack. A folder at either --out output name is refused too, so no write fails part-way."""
    if os.path.lexists(args.pack_out):
        if not os.path.isdir(args.pack_out):
            return f"--pack-out {args.pack_out} exists and is not a folder"
        allowed = f"blind-pack-{args.round}.md"
        others = sorted(n for n in os.listdir(args.pack_out) if n != allowed)
        if others:
            return (f"--pack-out {args.pack_out} already holds {', '.join(others)}; it must be missing, empty, or "
                    f"hold only {allowed}")
        # The one accepted entry must be a regular file, judged by lstat: a folder there would make the pack's
        # os.replace fail after the report was already written, and a symlink there is the blind reader's folder
        # pointing elsewhere (a symlink to a file is replaced by _write, but nothing but a plain pack belongs here).
        prior = os.path.join(args.pack_out, allowed)
        if os.path.lexists(prior) and not stat.S_ISREG(os.lstat(prior).st_mode):
            return f"--pack-out {args.pack_out} holds {allowed} but it is not a regular file"
    if _inside(args.out, args.runs):
        return f"--out {args.out} is inside the runs dir {args.runs}"
    if _inside(args.pack_out, args.runs):
        return f"--pack-out {args.pack_out} is inside the runs dir {args.runs}"
    if _inside(args.pack_out, args.out):
        return f"--pack-out {args.pack_out} is --out {args.out} or inside it"
    if _inside(args.out, args.pack_out):
        return f"--out {args.out} is inside --pack-out {args.pack_out}"
    # A folder at an --out output name would make its os.replace fail part-way through the writes. lstat, so a
    # symlink there (even one to a folder) is not refused: _write replaces the link itself.
    for name in (f"report-{args.round}.md", f"blind-key-{args.round}.json"):
        p = os.path.join(args.out, name)
        if os.path.lexists(p) and stat.S_ISDIR(os.lstat(p).st_mode):
            return f"--out {args.out} holds a folder named {name}"
    return None


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog="report.py", description=__doc__.splitlines()[0])
    ap.add_argument("--runs", default=DEFAULT_RUNS, help=f"run folders (default {DEFAULT_RUNS})")
    ap.add_argument("--answers", default=str(DEFAULT_ANSWERS), help="answers.json (default: the repo's)")
    ap.add_argument("--pricing", default=None, help="replay-pricing.json (optional)")
    ap.add_argument("--scores", default=None,
                    help="Designer-Model's scorer out dir (blind-key.csv, scores/<blind id>.json); optional")
    ap.add_argument("--out", required=True,
                    help="folder for the report and the blind key, created when absent; never inside --runs")
    ap.add_argument("--pack-out", required=True,
                    help="folder for the blind pack alone, created when absent; not --out, not inside --out or "
                         "--runs, and --out not inside it; if it exists it must be empty or hold only "
                         "blind-pack-<round>.md")
    ap.add_argument("--round", default="round", help="round name used in the output file names")
    ap.add_argument("--seed", type=int, default=0, help="blind pack shuffle seed")
    args = ap.parse_args(argv)

    if not ROUND_RE.fullmatch(args.round) or ".." in args.round:
        print(f"report.py: --round {args.round!r} must be wholly {ROUND_RE.pattern} with no '..'; nothing written",
              file=sys.stderr)
        return 2
    if not os.path.isdir(args.runs):
        print(f"report.py: runs dir {args.runs} is not a folder", file=sys.stderr)
        return 2
    why = _refusal(args)
    if why:
        print(f"report.py: {why}; nothing written", file=sys.stderr)
        return 2
    try:
        answers = json.loads(Path(args.answers).read_text(encoding="utf-8"))["answers"]
        pricing = load_pricing(args.pricing) if args.pricing else None
        key_rows = read_blind_key(args.scores) if args.scores else None
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"report.py: cannot read an input: {e}", file=sys.stderr)
        return 2

    rs = load_runs(args.runs)
    answered = [r for r in rs.normal if r.case in answers]
    no_answer = [(r.run_id, "no answer for case") for r in rs.normal if r.case not in answers]
    rs = dataclasses.replace(rs, normal=answered, excluded=rs.excluded + no_answer)
    joined = (join_scores(args.scores, key_rows, [(r, answers[r.case]) for r in answered])
              if key_rows is not None else {})
    scores = [score_run(r, answers[r.case], joined.get(r.run_id)) for r in answered]
    stats = aggregate(scores)

    command = "python3 model/reporting/report.py " + shlex.join(argv)
    md = render_report(rs, scores, stats, command=command, runs_dir=args.runs, answers_path=args.answers,
                       pricing=pricing, pricing_path=args.pricing, scores_dir=args.scores,
                       generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    pack, key = build_blind_pack(scores, args.seed)

    out, pack_out = Path(args.out), Path(args.pack_out)
    out.mkdir(parents=True, exist_ok=True)
    pack_out.mkdir(parents=True, exist_ok=True)
    paths = [out / f"report-{args.round}.md", pack_out / f"blind-pack-{args.round}.md",
             out / f"blind-key-{args.round}.json"]
    _write(paths[0], md)
    _write(paths[1], pack)
    _write(paths[2], json.dumps(key, indent=2) + "\n")
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
