import re


def family_of(model: str) -> str | None:
    tokens = re.sub(r"\([^()]*\)$", "", model.lower()).split("-")
    if tokens[0] == "gpt":
        return "openai"
    if "neon" in tokens:
        return "neon"
    return "helium" if "helium" in tokens else None
