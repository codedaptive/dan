"""Review recheck."""
from collections.abc import Callable


def _union(lists) -> list:
    return list(dict.fromkeys(item for items in lists for item in items))


def batch_row(rows: list[dict]) -> dict:
    """The batch's row: "time", "M" and "wo" of the last row; "overlapping", "files" and "set" (each row's "set", or
    its "wo") as unions in row order; "zones" as a sorted union; "batch" as each row's "wo"."""
    newest = rows[-1]
    return {"time": newest["time"], "M": newest["M"], "wo": newest["wo"],
            "overlapping": _union(row["overlapping"] for row in rows),
            "zones": sorted(_union(row["zones"] for row in rows)),
            "files": _union(row.get("files", []) for row in rows),
            "set": _union(row.get("set") or [row["wo"]] for row in rows),
            "batch": [row["wo"] for row in rows]}


def recheck_batch(rows: list[dict], contains: Callable[[str, str], bool]) -> list[int]:
    """The indexes of the rows the next recheck runs, in file order: the first pending move row alone; else every
    pending row whose M equals the newest pending row's M or is contained in it (contains(newest, M), never called
    for an equal M); [] when nothing is pending."""
    pending = [i for i, row in enumerate(rows) if "done" not in row]
    move = next((i for i in pending if rows[i].get("move")), None)
    if move is not None:
        return [move]
    if not pending:
        return []
    newest = rows[pending[-1]]["M"]
    return [i for i in pending if rows[i]["M"] == newest or contains(newest, rows[i]["M"])]


def recheck_slow_source(row: dict, landed: Callable[[str], dict | None]) -> tuple[str, dict]:
    """(head, source) for report_slow_tests: "<wos> recheck at M <M[:10]>", with wos row["batch"] or [row["wo"]], and
    {"wo", "zone" (landed(wo)'s, or None), "stage": 5, "commit": M}."""
    head = f"{', '.join(row.get('batch') or [row['wo']])} recheck at M {row['M'][:10]}"
    return head, {"wo": row["wo"], "zone": (landed(row["wo"]) or {}).get("zone"), "stage": 5, "commit": row["M"]}


def add_recheck_commit(items: list[dict], fid: str, M: str) -> bool:
    """Append M to the "Ms" of the item whose "id" is fid, unless it is there; True when items changed."""
    item = next(item for item in items if item["id"] == fid)
    if M in item["Ms"]:
        return False
    item["Ms"].append(M)
    return True
