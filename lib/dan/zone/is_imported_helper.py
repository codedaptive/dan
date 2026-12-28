import re

from dan.zone.storage import children, is_file


def is_imported_helper(path, *, ports):
    module = path.stem
    if not module.isidentifier():
        return False
    listed = rf"(?:[\w.]+(?:[ \t]+as[ \t]+\w+)?[ \t]*,[ \t]*)*{module}(?!\w)"
    gap = r"(?:\s|#.*\n)*"
    imports = re.compile(
        rf"^[ \t]*(?:import[ \t]+{listed}"
        rf"|from(?:[ \t]*\.[ \t]*|[ \t]+){module}(?:\.\w+)*[ \t]+import\b"
        rf"|from[ \t]*\.[ \t]*import[ \t]+{listed}"
        rf"|from[ \t]*\.[ \t]*import[ \t]*\({gap}(?:\w+(?:\s+as\s+\w+)?{gap},{gap})*{module}(?!\w))",
        re.MULTILINE,
    )
    return any(
        _matches(sibling, imports, ports=ports)
        for sibling in children(path.parent, ports=ports)
        if sibling != path and sibling.suffix == ".py" and is_file(sibling, ports=ports)
    )


def _matches(path, pattern, *, ports):
    try:
        text = ports.files.read_text(path, errors="replace")
    except OSError:
        return False
    return bool(pattern.search(text))
