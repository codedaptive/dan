from collections.abc import Sequence

from dan.landing.checks.failure_names import failure_names

_PROVED_NOTHING = {
    "ANSWERED": "the base rerun was answered from a cached record and proved nothing for them",
    "FAIL": "the base rerun failed without naming them and proved nothing for them",
    "HUNG": "the base rerun timed out and proved nothing for them",
    "PARTIAL": "the base proved nothing for them",
    "UNPLACED": "the base did not run them and proved nothing for them",
}


def base_result(entries: Sequence[dict | str]) -> str:
    """What the base run showed for G7 failures that fail with the landing: "pass on the base" for those whose entry
    carries no "base"; for an entry with "base_failed", those tests failed on the base too and the rest are said as
    its kind says; and for each other kind of base result the failures it names and that the base proved nothing
    for them, joined with "; "."""
    plain = [entry for entry in entries if not isinstance(entry, dict) or "base" not in entry]
    if len(plain) == len(entries):
        return "pass on the base"
    kinds: dict[str, list[dict]] = {}
    split = []
    for entry in entries:
        if isinstance(entry, dict) and entry.get("base_failed"):
            split.append(_split(entry))
        elif isinstance(entry, dict) and "base" in entry:
            kinds.setdefault(entry["base"], []).append(entry)
    parts = [f"{failure_names(plain)} pass on the base"] if plain else []
    parts.extend(split)
    parts.extend(f"{failure_names(held)}: {_said(kind)}" for kind, held in kinds.items())
    return "; ".join(parts)


def _said(kind: str) -> str:
    return _PROVED_NOTHING.get(kind, f"the base rerun ended {kind} and proved nothing for them")


def _split(entry: dict) -> str:
    rest = [test for test in entry["tests"] if test not in entry["base_failed"]]
    return f"{', '.join(entry['base_failed'])} failed on the base too; {', '.join(rest)}: {_said(entry['base'])}"
