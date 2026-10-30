"""The report markdown Bob reads.

Sections, in order: header (command, inputs, the scorer dir and how many runs it has scored, data time range,
generation time); per setup; per setup x case; per run; verdict source (which verdict the verdict columns use,
and every run where the blind scorer's verdict differs from ours); defects found (scorer); blocking findings
outside the answer (scorer); candidate matches (file + line; proposed, never counted), with the blocking
findings proposed for no defect; not yet scored; excluded and running runs; the rules. Defects found come only
from the blind scorer; a run it has not scored shows "not yet scored" and is left out of defects-found means.
Every table is followed by one line `command: <command> · data: <start> – <end>` so each number carries the
command that produced it and the time range of the data it was computed from.
"""
from __future__ import annotations

from datetime import datetime

from .pricing import PENDING, PriceRow
from .runs import RunSet
from .score import (BLOCKING_RULE, CANDIDATE_RULE, FINDINGS_RULE, SCORER_RULE, VERDICT_SOURCE_RULE, RunScore,
                    SetupStats, Spread, setup_label)

DASH = "\u2014"
NOT_SCORED = "not yet scored"
# How many body lines of a blocking finding proposed for no defect the report quotes; enough for the title,
# severity and the first sentence of the argument, short enough that the section stays a list.
BODY_LINES = 6


def _iso(dt: datetime | None) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else DASH


def _f(v: float | None) -> str:
    return DASH if v is None else f"{v:.2f}"


def _num(v: float) -> str:
    """Whole numbers as integers (counts, 0/1 flags), anything else with 2 decimals."""
    return str(int(v)) if float(v).is_integer() else f"{v:.2f}"


def _range(vals: list[float]) -> str:
    return f"{_num(min(vals))}\u2013{_num(max(vals))}"


def _mean_range(vals: list[float]) -> str:
    """mean (min–max), or a dash when there are no values."""
    return f"{_f(sum(vals) / len(vals))} ({_range(vals)})" if vals else DASH


def _cell(s: object) -> str:
    """Table-cell text: pipes escaped and newlines flattened so a value never breaks the table."""
    return str(s).replace("|", "\\|").replace("\n", " ")


def _line(s: object) -> str:
    """List-item text: newlines flattened so a value from an input file stays on its own list line."""
    return " ".join(str(s).split())


def _table(head: list[str], rows: list[list[object]], footer: str) -> list[str]:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(_cell(c) for c in r) + " |" for r in rows]
    return out + ["", footer, ""]


def _cost(row: PriceRow | None) -> str:
    if row is None:
        return PENDING
    s = _f(row.cost_usd)
    return s if row.cost_complete else f"{s} (incomplete)"


def _setup_pricing(st: SetupStats, pricing: dict[str, PriceRow] | None) -> tuple[str, str, str]:
    """(cost, model time, tool time) cells for a setup: mean (min–max) over its priced runs."""
    rows = [pricing[s.run.run_id] for s in st.runs if pricing and s.run.run_id in pricing]
    if not rows:
        return PENDING, PENDING, PENDING
    costs = [r.cost_usd for r in rows if r.cost_usd is not None]
    cost = _mean_range(costs)
    if any(not r.cost_complete for r in rows):
        cost += " (incomplete)"
    if len(rows) < st.n:
        cost += f" ({len(rows)} of {st.n} priced)"
    model_t = _mean_range([r.model_time_s for r in rows if r.model_time_s is not None])
    tool_t = _mean_range([r.tool_time_s for r in rows if r.tool_time_s is not None])
    return cost, model_t, tool_t


def _spread_cells(sp: Spread | None) -> list[str]:
    """mean, sd, min–max; three dashes when there is no spread (a setup with no scored run)."""
    if sp is None:
        return [DASH, DASH, DASH]
    return [_f(sp.mean), _f(sp.stdev), _range([sp.min, sp.max])]


def _quote(lines: list[str]) -> list[str]:
    """Body lines quoted, so a line starting with `|` or `#` stays inside the quote and never forms a table or
    heading of the report."""
    return [f"  > {line}" if line.strip() else "  >" for line in lines]


def _agree(s: RunScore) -> str:
    a = s.verdicts_agree
    return DASH if a is None else ("yes" if a else "no")


def render_report(runset: RunSet, scores: list[RunScore], stats: list[SetupStats], *, command: str, runs_dir: str,
                  answers_path: str, pricing: dict[str, PriceRow] | None, pricing_path: str | None,
                  generated_at: str, scores_dir: str | None = None) -> str:
    starts = [r.started for r in runset.normal if r.started is not None]
    start, end = (_iso(min(starts)), _iso(max(starts))) if starts else (DASH, DASH)
    footer = f"command: {command} · data: {start} \u2013 {end}"
    by_id = sorted(scores, key=lambda s: s.run.run_id)
    scored = [s for s in by_id if s.scored]
    not_scored = [s for s in by_id if not s.scored]
    out: list[str] = [
        "# Reviewer-replay report",
        "",
        f"- command: `{command}`",
        f"- runs: {runs_dir}",
        f"- answers: {answers_path}",
        f"- pricing: {pricing_path if pricing is not None and pricing_path else PENDING}",
        f"- scorer: {scores_dir or 'none given'}; scored {len(scored)} of {len(scores)}; not yet scored "
        f"{len(not_scored)} (left out of defects-found means)",
        f"- data: {start} \u2013 {end} (earliest and latest start of the runs with an answer)",
        f"- generated: {generated_at}",
        f"- runs with an answer: {len(scores)}; excluded: {len(runset.excluded)}; running: {len(runset.running)}",
        "",
        "Defects found are the blind scorer's (see Rules: Defects found); file + line candidates are shown apart "
        "and never counted. Verdict right and false FAIL use our extracted verdict (see Verdict source).",
        "",
    ]

    out += ["## Per setup", ""]
    rows = []
    for st in stats:
        turns = [s.run.num_turns for s in st.runs if s.run.num_turns is not None]
        cost, model_t, tool_t = _setup_pricing(st, pricing)
        found_sum = f"{st.defects_found_sum}/{st.defects_total_sum}" if st.scored else DASH
        rows.append([st.label, st.n, f"{st.scored}/{st.n}", *_spread_cells(st.defects_found),
                     *_spread_cells(st.false_fail), *_spread_cells(st.verdict_right), found_sum,
                     _mean_range(turns), cost, model_t, tool_t,
                     "n < 2: not compared" if st.n < 2 else ""])
    out += _table(["setup", "n", "scored", "defects found mean (scored runs)", "sd", "min\u2013max",
                   "false FAIL mean", "sd", "min\u2013max", "verdict right mean", "sd", "min\u2013max",
                   "defects found sum/total (scored runs)", "turns mean (min\u2013max)",
                   "cost USD mean (min\u2013max)", "model time s mean (min\u2013max)",
                   "tool time s (wall) mean (min\u2013max)", "note"], rows, footer)

    out += ["## Per setup x case", ""]
    rows = []
    for st in stats:
        by_case: dict[str, list[RunScore]] = {}
        for s in st.runs:
            by_case.setdefault(s.run.case, []).append(s)
        for case in sorted(by_case):
            ss = by_case[case]
            k = len(ss)
            sc = [s.defects_found for s in ss if s.scored]
            rows.append([st.label, case, k, f"{len(sc)}/{k}", _f(sum(sc) / len(sc)) if sc else DASH,
                         _f(sum(s.false_fail for s in ss) / k), _f(sum(s.verdict_right for s in ss) / k)])
    out += _table(["setup", "case", "n", "scored", "defects found mean (scored runs)", "false FAIL mean",
                   "verdict right mean"], rows, footer)

    out += ["## Per run", ""]
    rows = []
    for s in by_id:
        row = pricing.get(s.run.run_id) if pricing is not None else None
        rows.append([s.run.run_id, s.run.case, setup_label(s.run), s.verdict, s.scorer_verdict or DASH, _agree(s),
                     s.expected, "yes" if s.verdict_right else "no", "yes" if s.false_fail else "no",
                     f"{s.defects_found}/{s.defects_total}" if s.scored else NOT_SCORED, len(s.candidates),
                     s.run.num_turns if s.run.num_turns is not None else DASH, _cost(row)])
    out += _table(["run", "case", "setup", "our verdict", "scorer verdict", "agree", "expected", "right",
                   "false FAIL", "defects found/total (scorer)", "candidates (never counted)", "turns", "cost USD"],
                  rows, footer)

    agree = [s for s in scored if s.verdicts_agree]
    differ = [s for s in scored if not s.verdicts_agree]
    out += ["## Verdict source", "", VERDICT_SOURCE_RULE, "",
            f"Our verdict and the scorer's agree on {len(agree)} of {len(scored)} scored runs.", ""]
    out += [f"- {s.run.run_id} ({s.run.case}): ours {s.verdict}, scorer {s.scorer_verdict}" for s in differ] \
        or ["No disagreements."]
    out.append("")

    out += ["## Defects found (scorer)", ""]
    if not scored:
        out += ["No run scored.", ""]
    for s in scored:
        out += [f"### {s.run.run_id} ({s.run.case}): {s.defects_found}/{s.defects_total}", ""]
        for n in sorted(s.scorer_found):
            where = s.scorer_where.get(n, "")
            out.append(f"- defect {n}: {'found' if s.scorer_found[n] else 'not found'}"
                       + (f": {_line(where)}" if where else ""))
        if s.scorer_notes:
            out.append(f"- notes: {_line(s.scorer_notes)}")
        out.append("")

    out += ["## Blocking findings outside the answer (scorer)", ""]
    listed = [s for s in scored if s.blocking_outside_answer]
    if not listed:
        out += ["None.", ""]
    for s in listed:
        out += [f"### {s.run.run_id} ({s.run.case})", ""]
        out += [f"- {_line(o.finding)}" + (f" ({_line(o.file)})" if o.file else "")
                for o in s.blocking_outside_answer]
        out.append("")

    out += ["## Candidate matches (file + line; proposed, never counted)", "",
            "Proposals made by the candidate rule (Rules: Candidates), for the reader to check against the scorer's "
            "reading. They change no number in this report.", ""]
    listed = [s for s in by_id if s.candidates or s.unmatched_blocking]
    if not listed:
        out += ["None.", ""]
    for s in listed:
        out += [f"### {s.run.run_id} ({s.run.case})", ""]
        out += [f"- defect {n} <- {title}" for n, title in s.candidates]
        if s.unmatched_blocking:
            out.append("- blocking findings proposed for no defect:")
            for f in s.unmatched_blocking:
                out.append(f"  - {f.title}")
                out += _quote(f.body.splitlines()[1:BODY_LINES])
        out.append("")

    out += [f"## Not yet scored ({len(not_scored)})", ""]
    out += [f"- {s.run.run_id}: {_line(s.not_scored)}" for s in not_scored] or ["None."]
    out.append("")

    out += [f"## Excluded runs ({len(runset.excluded)})", ""]
    out += [f"- {rid}: {reason}" for rid, reason in runset.excluded] or ["None."]
    out += ["", f"## Running runs ({len(runset.running)})", ""]
    out += [f"- {rid}" for rid in runset.running] or ["None."]
    out.append("")

    out += ["## Rules", "", f"Findings: {FINDINGS_RULE}", "", f"Blocking: {BLOCKING_RULE}", "",
            f"Defects found: {SCORER_RULE}", "", f"Candidates (never counted): {CANDIDATE_RULE}", ""]
    return "\n".join(out)
