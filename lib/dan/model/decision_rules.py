from collections.abc import Sequence
from dataclasses import replace

from dan.model.decision import Decision


def decision_rules(recorded: Sequence[Decision], words: str = "", replaced: bool = False) -> list[Decision]:
    terms = words.casefold().split()
    next_dates: dict[str, str] = {}
    matches: list[Decision] = []
    for decision in reversed(recorded):
        subject = decision.subject
        next_date = next_dates.get(subject)
        next_dates[subject] = decision.date
        if decision.replaced is None and next_date is not None:
            decision = replace(decision, replaced=next_date)
        if not replaced and decision.replaced is not None:
            continue
        if all(term in subject.casefold() for term in terms):
            matches.append(decision)
    return sorted(matches, key=lambda decision: decision.date, reverse=True)
