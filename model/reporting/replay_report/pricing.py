"""Optional replay-pricing input (model-cost-analysis's replay-pricing.json), read-only.

Only the `runs` list is read. `turns.num_turns` is read into PriceRow but the report does not show it: turns
come from the result event. Each row is joined to a run on `run` == the run folder name. Keys other than the
ones PriceRow holds are ignored. Prices are never computed here: a run absent from the file, or no file at all,
is shown as "pending replay-pricing".
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

PENDING = "pending replay-pricing"


@dataclass
class PriceRow:
    cost_usd: float | None
    cost_complete: bool
    num_turns: int | None
    model_time_s: float | None
    tool_time_s: float | None


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def load_pricing(path: str | Path) -> dict[str, PriceRow]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: dict[str, PriceRow] = {}
    for row in data.get("runs") or []:
        if not isinstance(row, dict) or not isinstance(row.get("run"), str):
            continue
        turns = row.get("turns")
        nt = turns.get("num_turns") if isinstance(turns, dict) else None
        out[row["run"]] = PriceRow(
            cost_usd=_num(row.get("cost_usd")),
            cost_complete=row.get("cost_complete") is True,
            num_turns=nt if isinstance(nt, int) and not isinstance(nt, bool) else None,
            model_time_s=_num(row.get("model_time_s")),
            tool_time_s=_num(row.get("tool_time_s")),
        )
    return out
