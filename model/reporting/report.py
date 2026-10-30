#!/usr/bin/env python3
"""replay-report CLI: one role-tuning round's reviewer-replay runs -> report, blind pack and blind key.

    python3 model/reporting/report.py [--runs DIR] [--answers PATH] [--pricing FILE] --out DIR
                                      [--round NAME] [--seed N]

Writes <out>/report-<round>.md, <out>/blind-pack-<round>.md and <out>/blind-key-<round>.json, and prints their
paths. Every input is read-only. Refused with exit 2 before anything is written: a --round that is not a plain
name (the whole value matching [A-Za-z0-9][A-Za-z0-9._-]*, no ".."), and an --out that is the runs dir or inside
it (by file identity, so symlinks and case-variant spellings count). Each output is written to a temp file and
renamed onto its name, so a symlink already at that name is replaced, not written through. Runs whose case has
no answer are listed as excluded ("no answer for case").
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import re
import shlex
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from replay_report.blind import build_blind_pack
from replay_report.pricing import load_pricing
from replay_report.render import render_report
from replay_report.runs import load_runs
from replay_report.score import aggregate, score_run

# report.py sits at <repo>/model/reporting/report.py; the default answers file is resolved from there so the
# CLI works from any working directory.
REPO = Path(__file__).resolve().parents[2]
# The harness writes live results to /private/tmp/rr-results/<run id>/ (model/benchmarks/reviewer-replay/README.md).
DEFAULT_RUNS = "/private/tmp/rr-results"
DEFAULT_ANSWERS = REPO / "model" / "benchmarks" / "reviewer-replay" / "answers" / "answers.json"


# --round is put into file names; a plain name with no "/" and no ".." cannot escape --out. Checked with
# fullmatch: `$` alone would also accept a name ending in "\n".
ROUND_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _inside(path: str, root: str) -> bool:
    """Whether path is root or lies under it, decided by file identity rather than spelling: each existing
    ancestor of path (symlinks and ".." resolved by realpath) is compared with os.path.samefile, so a
    case-variant spelling on a case-insensitive volume (APFS), a symlink or an equal path are all caught."""
    p = os.path.realpath(path)
    while True:
        if os.path.exists(p) and os.path.samefile(p, root):
            return True
        parent = os.path.dirname(p)
        if parent == p:
            return False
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


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog="report.py", description=__doc__.splitlines()[0])
    ap.add_argument("--runs", default=DEFAULT_RUNS, help=f"run folders (default {DEFAULT_RUNS})")
    ap.add_argument("--answers", default=str(DEFAULT_ANSWERS), help="answers.json (default: the repo's)")
    ap.add_argument("--pricing", default=None, help="replay-pricing.json (optional)")
    ap.add_argument("--out", required=True, help="output folder, created when absent; never inside --runs")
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
    if _inside(args.out, args.runs):
        print(f"report.py: --out {args.out} is inside the runs dir {args.runs}; nothing written", file=sys.stderr)
        return 2
    try:
        answers = json.loads(Path(args.answers).read_text(encoding="utf-8"))["answers"]
        pricing = load_pricing(args.pricing) if args.pricing else None
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"report.py: cannot read an input: {e}", file=sys.stderr)
        return 2

    rs = load_runs(args.runs)
    answered = [r for r in rs.normal if r.case in answers]
    no_answer = [(r.run_id, "no answer for case") for r in rs.normal if r.case not in answers]
    rs = dataclasses.replace(rs, normal=answered, excluded=rs.excluded + no_answer)
    scores = [score_run(r, answers[r.case]) for r in answered]
    stats = aggregate(scores)

    command = "python3 model/reporting/report.py " + shlex.join(argv)
    md = render_report(rs, scores, stats, command=command, runs_dir=args.runs, answers_path=args.answers,
                       pricing=pricing, pricing_path=args.pricing,
                       generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    pack, key = build_blind_pack(scores, args.seed)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / f"report-{args.round}.md", out / f"blind-pack-{args.round}.md",
             out / f"blind-key-{args.round}.json"]
    _write(paths[0], md)
    _write(paths[1], pack)
    _write(paths[2], json.dumps(key, indent=2) + "\n")
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
