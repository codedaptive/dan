"""The report markdown Bob reads.

Sections, in order: header (command, inputs, data time range, generation time); per setup; per setup x case;
per run; unmatched blocking findings (for Designer-Model's blind read); excluded and running runs; the rules.
Every table is followed by one line `command: <command> · data: <start> – <end>` so each number carries the
command that produced it and the time range of the data it was computed from.
"""
from __future__ import annotations

from datetime import datetime

from .pricing import PENDING, PriceRow
from .runs import RunSet
from .score import BLOCKING_RULE, FINDINGS_RULE, MATCHING_RULE, RunScore, SetupStats, Spread, setup_label

DASH = "\u2014"
# How many body lines of an unmatched blocking finding the report quotes; enough for the title, severity and the
# first sentence of the argument, short enough that the section stays a list.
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


def _spread_cells(sp: Spread) -> list[str]:
    return [_f(sp.mean), _f(sp.stdev), _range([sp.min, sp.max])]


def render_report(runset: RunSet, scores: list[RunScore], stats: list[SetupStats], *, command: str, runs_dir: str,
                  answers_path: str, pricing: dict[str, PriceRow] | None, pricing_path: str | None,
                  generated_at: str) -> str:
    starts = [r.started for r in runset.normal if r.started is not None]
    start, end = (_iso(min(starts)), _iso(max(starts))) if starts else (DASH, DASH)
    footer = f"command: {command} · data: {start} \u2013 {end}"
    out: list[str] = [
        "# Reviewer-replay report",
        "",
        f"- command: `{command}`",
        f"- runs: {runs_dir}",
        f"- answers: {answers_path}",
        f"- pricing: {pricing_path if pricing is not None and pricing_path else PENDING}",
        f"- data: {start} \u2013 {end} (earliest and latest start of the scored runs)",
        f"- generated: {generated_at}",
        f"- scored runs: {len(scores)}; excluded: {len(runset.excluded)}; running: {len(runset.running)}",
        "",
    ]

    out += ["## Per setup", ""]
    rows = []
    for st in stats:
        turns = [s.run.num_turns for s in st.runs if s.run.num_turns is not None]
        cost, model_t, tool_t = _setup_pricing(st, pricing)
        rows.append([st.label, st.n, *_spread_cells(st.defects_found), *_spread_cells(st.false_fail),
                     *_spread_cells(st.verdict_right), f"{st.defects_found_sum}/{st.defects_total_sum}",
                     _mean_range(turns), cost, model_t, tool_t,
                     "n < 2: not compared" if st.n < 2 else ""])
    out += _table(["setup", "n", "defects found mean", "sd", "min\u2013max", "false FAIL mean", "sd",
                   "min\u2013max", "verdict right mean", "sd", "min\u2013max", "defects found sum/total",
                   "turns mean (min\u2013max)", "cost USD mean (min\u2013max)", "model time s mean (min\u2013max)",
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
            rows.append([st.label, case, k, _f(sum(s.defects_found for s in ss) / k),
                         _f(sum(s.false_fail for s in ss) / k), _f(sum(s.verdict_right for s in ss) / k)])
    out += _table(["setup", "case", "n", "defects found mean", "false FAIL mean", "verdict right mean"], rows,
                  footer)

    out += ["## Per run", ""]
    rows = []
    for s in sorted(scores, key=lambda s: s.run.run_id):
        row = pricing.get(s.run.run_id) if pricing is not None else None
        rows.append([s.run.run_id, s.run.case, setup_label(s.run), s.verdict, s.expected,
                     "yes" if s.verdict_right else "no", "yes" if s.false_fail else "no",
                     f"{s.defects_found}/{s.defects_total}",
                     s.run.num_turns if s.run.num_turns is not None else DASH, _cost(row)])
    out += _table(["run", "case", "setup", "verdict", "expected", "right", "false FAIL", "defects found/total",
                   "turns", "cost USD"], rows, footer)

    out += ["## Unmatched blocking findings, for Designer-Model's blind read", ""]
    listed = [s for s in sorted(scores, key=lambda s: s.run.run_id) if s.unmatched_blocking]
    if not listed:
        out += ["None.", ""]
    for s in listed:
        out += [f"### {s.run.run_id} ({s.run.case})", ""]
        for f in s.unmatched_blocking:
            out.append(f"- {f.title}")
            # Quoted, so a body line starting with `|` or `#` stays inside the quote and never forms a table
            # or heading of the report.
            out += [f"  > {line}" if line.strip() else "  >" for line in f.body.splitlines()[1:BODY_LINES]]
        out.append("")

    out += [f"## Excluded runs ({len(runset.excluded)})", ""]
    out += [f"- {rid}: {reason}" for rid, reason in runset.excluded] or ["None."]
    out += ["", f"## Running runs ({len(runset.running)})", ""]
    out += [f"- {rid}" for rid in runset.running] or ["None."]
    out.append("")

    out += ["## Rules", "", f"Findings: {FINDINGS_RULE}", "", f"Blocking: {BLOCKING_RULE}", "",
            f"Matching: {MATCHING_RULE}", ""]
    return "\n".join(out)
