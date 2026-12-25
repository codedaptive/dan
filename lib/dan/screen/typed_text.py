"""typed_text: what of one ANSI line was drawn at normal intensity."""
from ._by_intensity import _by_intensity


def typed_text(line):
    """The characters of one ANSI line drawn at normal intensity (faint text dropped)."""
    return _by_intensity(line)[0]
