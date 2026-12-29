import re

_ANTHROPIC = ("claude", "opus", "sonnet", "haiku", "fable")


def family_of(model: str) -> str | None:
    tokens = re.sub(r"\([^()]*\)$", "", model.lower()).split("-")
    if tokens[0] == "gpt":
        return "openai"
    if tokens[0] == "grok":
        return "grok"
    if tokens[0] in _ANTHROPIC:
        return "anthropic"
    if "neon" in tokens:
        return "neon"
    return "helium" if "helium" in tokens else None
