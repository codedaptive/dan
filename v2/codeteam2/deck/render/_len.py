"""A row's width in cells."""


def _len(row):
    return sum(len(text) for text, _ in row)
