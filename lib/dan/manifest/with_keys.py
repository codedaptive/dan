import json
import tomllib


def _lines(values: dict[str, str]) -> list[str]:
    return [f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in values.items()]


def _blank_key(line: str, branches: dict[str, str]) -> str | None:
    try:
        values = tomllib.loads(line)
    except tomllib.TOMLDecodeError:
        return None
    return next((key for key, value in values.items()
                 if key in branches and isinstance(value, str) and not value.strip()), None)


def _fill_branches(lines: list[str], start: int, branches: dict[str, str]) -> None:
    missing = dict(branches)
    for i in range(start, len(lines)):
        if lines[i].lstrip().startswith("["):
            break
        key = _blank_key(lines[i], missing)
        if key is not None:
            lines[i:i + 1] = _lines({key: missing.pop(key)})
    lines[start:start] = _lines(missing)


def _insert(text: str, top: dict[str, str], branches: dict[str, str]) -> str:
    lines = text.splitlines(keepends=True)
    if lines and not text.endswith("\n"):
        lines[-1] += "\n"
    first = next((i for i, line in enumerate(lines) if line.lstrip().startswith("[")), len(lines))
    lines[first:first] = _lines(top)
    if branches:
        for i, line in enumerate(lines):
            if line.partition("#")[0].strip() == "[branches]":
                _fill_branches(lines, i + 1, branches)
                break
        else:
            lines.extend(["\n[branches]\n", *_lines(branches)])
    return "".join(lines)


def with_keys(text: str, top: dict[str, str], branches: dict[str, str]) -> str:
    updated = _insert(text, top, branches)
    expected = tomllib.loads(text)
    expected.update(top)
    if branches:
        expected.setdefault("branches", {}).update(branches)
    if tomllib.loads(updated) != expected:
        raise ValueError("adding team answers would change other manifest values")
    return updated
