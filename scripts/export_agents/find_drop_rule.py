"""find_drop_rule: the first drop rule (7, then 1, 2, 3, 4, 6) with a hit in a piece of text."""
from export_agents.load_scrub_rules import ScrubRules
from export_agents.persona_pattern import persona_pattern


def find_drop_rule(text: str, personas: dict[str, str | None], rules: ScrubRules) -> int | None:
    unnamed = persona_pattern(tuple(word for word, name in personas.items() if name is None))
    if unnamed and unnamed.search(text):
        return 7
    return next((rule for rule, pattern in rules.drops if pattern.search(text)), None)
