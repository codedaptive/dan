import json

from .moot_error import MootError


def read_answer(raw: bytes) -> dict:
    try:
        answer = json.loads(raw)
    except ValueError as exc:
        raise MootError(str(exc)) from exc
    if not isinstance(answer, dict):
        raise MootError("Expected a JSON-RPC object")
    result = answer.get("result")
    if not isinstance(result, dict):
        error = answer.get("error")
        if isinstance(error, dict) and error.get("message"):
            raise MootError(error["message"])
        raise MootError("Missing JSON-RPC result object")
    if result.get("isError"):
        raise MootError(_reason(result.get("content")))
    content = result.get("structuredContent")
    if not isinstance(content, dict):
        raise MootError("Missing structuredContent object")
    return content


def _reason(blocks: object) -> str:
    if isinstance(blocks, list):
        texts = [block["text"] for block in blocks if isinstance(block, dict)
                 and block.get("type") == "text" and isinstance(block.get("text"), str)]
        if texts:
            return "\n".join(texts)
    return "Moot tool failed"
