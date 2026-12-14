"""A render's rows with every `~` motion word removed: the still deck."""
from ..model.row import Row


def strip(rows: list[Row]) -> list[Row]:
    return [[(text, " ".join(w for w in (colour or "").split() if not w.startswith("~")) or None)
             for text, colour in row] for row in rows]
