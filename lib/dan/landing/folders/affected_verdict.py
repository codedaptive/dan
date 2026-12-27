from collections.abc import Iterable


def affected_verdict(reasons: list[dict], missing: Iterable[str]) -> str | None:
    refusals = [f"{reason['detail']} (owner: Ting)" for reason in reasons if reason["kind"] == "cut-short"]
    names = ", ".join(missing)
    if names and any(reason["kind"] == "not-indexed" for reason in reasons):
        refusals.append(f"not in the index: {names} (owner: Ting)")
    return "; ".join(refusals) or None
