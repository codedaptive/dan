from dan.transcripts._codex_payloads import _codex_payloads
from dan.transcripts.codex_rollout import CodexRollout
from dan.transcripts.codex_tokens import CodexTokens


def read_codex_rollout(data: bytes) -> CodexRollout:
    meta: dict = {}
    turn: dict = {}
    total = CodexTokens()
    by_model: dict[str, CodexTokens] = {}
    for kind, payload in _codex_payloads(data):
        if kind == "session_meta":
            meta = payload
        elif kind == "turn_context":
            turn = payload
        elif kind == "token_count" and (usage := _usage(payload)) is not None:
            latest = CodexTokens.from_usage(usage)
            growth = latest - total
            total = latest
            if growth != CodexTokens():
                model = _text(turn.get("model")) or ""
                by_model[model] = by_model.get(model, CodexTokens()) + growth
    return CodexRollout(_text(meta.get("id")), _text(meta.get("cli_version")), _text(turn.get("model")),
                        _text(turn.get("effort")), total, by_model)


def _usage(payload: dict) -> dict | None:
    info = payload.get("info")
    usage = info.get("total_token_usage") if isinstance(info, dict) else None
    return usage if isinstance(usage, dict) else None


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None
