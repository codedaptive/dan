"""_message: a transcript record's message dict."""


def _message(rec):
    message = rec.get("message")
    return message if isinstance(message, dict) else {}
