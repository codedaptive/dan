"""Count overlapping test runs once."""
from collections.abc import Callable, Iterable


def run_union(rows: Iterable[dict], run_seconds: Callable[[dict], float]) -> float:
    """The length of the union of [end - run_seconds(row), end] over the rows with "end", plus run_seconds(row) for
    each row without one."""
    rows = list(rows)
    total = sum((run_seconds(row) for row in rows if "end" not in row), 0.0)
    reach = float("-inf")
    for start, end in sorted((row["end"] - run_seconds(row), row["end"]) for row in rows if "end" in row):
        total += max(0.0, end - max(start, reach))
        reach = max(reach, end)
    return total


def test_run_s(rows: list[dict], is_test: Callable[[str], bool], run_seconds: Callable[[dict], float]) -> float:
    """run_union over the rows whose row.get("step") or row.get("name") satisfies is_test."""
    return run_union((row for row in rows if is_test(row.get("step") or row.get("name"))), run_seconds)
