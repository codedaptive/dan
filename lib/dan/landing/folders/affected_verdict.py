from collections.abc import Iterable


def affected_verdict(reasons: list[dict], missing: Iterable[str]) -> str | None:
    """Why an incomplete Ting answer cannot decide a move, or None when it can.
    missing holds the asked files the index lacks (SPEC v5.5 §5 step 2)."""
    owners = {"unresolved": "the lane that declares this repository's resolution rules in Ting's project config",
              "cut-short": "Ting"}
    refusals = [f"{reason['detail']} (owner: {owners[reason['kind']]})" for reason in reasons
                if reason["kind"] in owners]
    names = ", ".join(missing)
    if names and any(reason["kind"] == "not-indexed" for reason in reasons):
        refusals.append(f"not in the index: {names} (owner: Ting)")
    return "; ".join(refusals) or None
