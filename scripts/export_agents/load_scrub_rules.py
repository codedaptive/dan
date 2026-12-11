"""Loads scrub_rules.toml once into compiled patterns for scrub_text."""
import re
import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path


@dataclass(frozen=True)
class ScrubRules:
    owner: re.Pattern
    drop_items: dict[str, list[int]]
    rulings: list[re.Pattern]
    jargon: list[tuple[re.Pattern, str]]
    prefixes: list[tuple[re.Pattern, str]]
    drops: list[tuple[int, re.Pattern]]


def _removal(pattern: str) -> re.Pattern:
    # At the text's start the piece takes the space after it; elsewhere the space before it.
    return re.compile(rf"^(?:{pattern})\s*|\s?(?:{pattern})")


def _drop_pattern(entry: dict) -> re.Pattern:
    parts = list(entry.get("patterns", []))
    words = entry.get("words", [])
    if words:
        alternation = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
        parts.append(rf"(?i:(?<!\w)(?:{alternation})(?!\w))")
    return re.compile("|".join(f"(?:{p})" for p in parts))


@cache
def load_scrub_rules() -> ScrubRules:
    data = tomllib.loads((Path(__file__).with_name("scrub_rules.toml")).read_text(encoding="utf-8"))
    return ScrubRules(
        owner=re.compile(rf"\b{re.escape(data['owner'])}\b"),
        drop_items=data["drop_items"],
        rulings=[_removal(p) for p in data["rulings"].values()],
        jargon=[(re.compile(e["pattern"]), e["with"]) for e in data["jargon"]],
        prefixes=[(re.compile(e["pattern"]), e["with"]) for e in data["prefixes"]],
        drops=[(e["rule"], _drop_pattern(e)) for e in data["drop"]],
    )
