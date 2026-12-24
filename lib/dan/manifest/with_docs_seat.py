import json
import tomllib


def _with_docs(line: str, seat: str) -> str | None:
    header = line.split("#", 1)[0].strip()
    if header.startswith("[") and header.endswith("]") and header[1:-1].strip() == "seats":
        return f"{line}{seat}\n"
    key, _, value = line.partition("=")
    root, dot, _ = key.partition(".")
    if root.strip() != "seats":
        return None
    if dot:
        return f"{line}seats.{seat}\n"
    if value.lstrip().startswith("{"):
        prefix, _, rest = line.partition("{")
        separator = " " if rest.lstrip().startswith("}") else ", "
        return f"{prefix}{{ {seat}{separator}{rest.lstrip()}"
    return None


def with_docs_seat(text: str, name: str) -> str:
    manifest = tomllib.loads(text)
    if any(entry.get("agent") == "docs" for entry in manifest.get("assistants", ())):
        return text
    if manifest.get("seats", {}).get("docs", name) != name:
        return text
    quoted = json.dumps(name, ensure_ascii=False)
    text += f'\n[[assistants]]\nname = {quoted}\nagent = "docs"\ntier = "design"\n'
    seat = f"docs = {quoted}"
    if "seats" not in manifest:
        return f"{text}\n[seats]\n{seat}\n"
    if "docs" in manifest["seats"]:
        return text
    expected = {**manifest["seats"], "docs": name}
    lines = text.splitlines(keepends=True)
    for index in reversed(range(len(lines))):
        replacement = _with_docs(lines[index], seat)
        if replacement is None:
            continue
        candidate = "".join([*lines[:index], replacement, *lines[index + 1:]])
        try:
            if tomllib.loads(candidate).get("seats") == expected:
                return candidate
        except tomllib.TOMLDecodeError:
            continue
    raise ValueError("Cannot insert docs into the manifest's seats table")
