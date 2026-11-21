# toml_code: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def toml_code(text: str) -> str:
    """TOML with each # comment replaced by a space; strings verbatim."""
    pieces, i, start = [], 0, 0
    while i < len(text):
        c = text[i]
        if c == "#":
            end = _line_end(text, i)
            pieces += [(False, text[start:i]), (False, " ")]
            i = start = end
            continue
        if c in "\"'":
            triple = text.startswith(c * 3, i)
            close = c * 3 if triple else c
            j = i + len(close)
            while True:
                if j >= len(text) or (not triple and text[j] == "\n"):
                    raise ValueError("unterminated string")
                if c == '"' and text[j] == "\\":
                    j += 2
                elif text.startswith(close, j):
                    j += len(close)
                    while triple and j < len(text) and text[j] == c:
                        j += 1                             # up to two quotes may end the string's own text
                    break
                else:
                    j += 1
            pieces += [(False, text[start:i]), (True, text[i:j])]
            i = start = j
            continue
        i += 1
    pieces.append((False, text[start:]))
    return _squash(pieces)
