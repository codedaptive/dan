from collections.abc import Iterable, Mapping

from dan.layout.parse_layout import parse_layout
from dan.layout.place import place


def layout_drift(text: str | None, base: str, tracked: Iterable[str],
                 untracked: Mapping[str, Iterable[str]]) -> list[str]:
    if text is None:
        return ["no layout declared"]
    layout = parse_layout(text)
    lines = []

    def check(paths: Iterable[str], origin: str) -> None:
        for path in sorted(paths):
            match = place(layout, path)
            if match.inside:
                continue
            if match.rule == "top" or not match.allowed:
                places = "top: " + ", ".join(layout.top)
            else:
                places = f"root {match.root}: " + "; ".join(
                    f"{kind}: {', '.join(globs)}" for kind, globs in match.allowed.items())
            lines.append(f"{path}: {origin}, outside the layout ({match.rule}); allowed: {places}")

    check(tracked, f"tracked on {base}")
    for lane in sorted(untracked):
        check(untracked[lane], f"untracked in {lane}")
    return lines
