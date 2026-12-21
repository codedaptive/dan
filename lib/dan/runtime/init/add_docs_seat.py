from __future__ import annotations

import json
import tomllib

from dan.manifest.landing import land_v55
from dan.ports.session import RuntimePorts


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


def _manifest(text: str, name: str) -> str:
    manifest = tomllib.loads(text)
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


def add_docs_seat(ports: RuntimePorts, t, new: bool) -> None:
    """For a new [land] v55 team with no docs assistant, append one `[[assistants]]` entry whose agent is "docs",
    named by seat_name(manifest, "docs"), to the manifest and to t.assistants, and give the manifest's `[seats]` a
    `docs` key when it has none, in whatever form its seats table is written (SPEC v5.5 §26 step 2, §24.3). Writes
    nothing when seat_name cannot be imported or refuses the manifest."""
    if not new or not land_v55(t) or any(a.get("agent") == "docs" for a in t.assistants.values()):
        return
    try:
        from dan.manifest.seats import seat_name
        name = seat_name(t.m, "docs")
    except (ImportError, ValueError):
        return
    text = ports.files.read_text(t.manifest)
    ports.files.write_text(t.manifest, _manifest(text, name))
    t.assistants[name] = {"name": name, "agent": "docs", "tier": "design"}
