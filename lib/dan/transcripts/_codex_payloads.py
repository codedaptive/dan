from collections.abc import Iterator

from dan.transcripts.tail import parse_lines


def _codex_payloads(data: bytes) -> Iterator[tuple[str, dict]]:
    for record in parse_lines(data):
        payload = record.get("payload")
        if not isinstance(payload, dict):
            continue
        kind = record.get("type")
        if kind == "event_msg" and payload.get("type") == "token_count":
            yield "token_count", payload
        elif kind in ("session_meta", "turn_context", "response_item"):
            yield kind, payload
