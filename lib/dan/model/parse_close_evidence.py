from collections.abc import Mapping

from dan.model.policy_fault import PolicyFault


def _is_close(entry: object) -> bool:
    match entry:
        case {"event": {"step": {"close": _, **others}}}:
            return not others
    return False


def parse_close_evidence(record: Mapping | None) -> tuple[str, ...]:
    if record is None:
        raise PolicyFault("absent")
    history = record.get("history")
    closes = [entry for entry in history if _is_close(entry)] if isinstance(history, list) else []
    if len(closes) != 1:
        raise PolicyFault("ambiguous-close" if closes else "no-close")
    match closes[0]:
        case {"evidence": list([_, *_]) as evidence} if all(isinstance(item, str) for item in evidence):
            return tuple(evidence)
    raise PolicyFault("malformed")
