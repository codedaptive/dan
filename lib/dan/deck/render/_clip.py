"""A row cut to width cells, with no closing mark."""


def _clip(row, width):
    out, left = [], max(0, width)
    for text, colour in row:
        if left <= 0:
            break
        out.append((text[:left], colour))
        left -= len(text)
    return out
