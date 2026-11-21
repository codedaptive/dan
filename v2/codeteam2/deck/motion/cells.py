"""The tagged segments of a render's rows, with their screen cells and motion effects; the Row and Cell shapes."""

Row = list[tuple[str, str | None]]
Cell = tuple[int, int, str, str | None, tuple]


def cells(rows: list[Row]) -> list[Cell]:
    """Extract tagged segments in screen order; the deck's glyphs each occupy one terminal cell."""
    out = []
    for y, row in enumerate(rows):
        x = 0
        for text, colour in row:
            words = (colour or "").split()
            effects = []
            for word in words:
                if word.startswith("~"):
                    effect, _, key = word[1:].partition(":")
                    if effect == "flash":
                        team, _, mid = key.rpartition(":")
                        key = (team, int(mid))
                    effects.append((effect, key or None))
            if effects:
                out.append((y, x, text, " ".join(w for w in words if not w.startswith("~")) or None,
                            tuple(effects)))
            x += len(text)
    return out
