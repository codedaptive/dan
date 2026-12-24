import re


def kept_lines(text: str) -> dict[str, tuple[str, str]]:
    kept = {}
    for line in text.splitlines():
        if not line.startswith("kept: "):
            continue
        fields = line.removeprefix("kept: ").split(maxsplit=2)
        if len(fields) < 2 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fields[1]):
            continue
        kept[fields[0]] = (fields[1], fields[2].strip() if len(fields) == 3 else "")
    return kept
