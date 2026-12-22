from dan.model.jin_refusal import JinRefusal


def refusal_text(refusal: str | JinRefusal | None) -> str | None:
    if not isinstance(refusal, dict):
        return refusal if isinstance(refusal, str) else None
    message = refusal.get("message")
    if not isinstance(message, str) or not message:
        return None
    files = refusal.get("files")
    if isinstance(files, list) and files and all(isinstance(path, str) for path in files):
        return f"{message} (files: {', '.join(files)})"
    return message
