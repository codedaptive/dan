# section_heads: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def section_heads(text):
    """(line index, line) of each `## ` heading outside fenced code blocks (``` or ~~~, closed by a run of the same
    character at least as long), in order."""
    heads, fence = [], None
    for i, line in enumerate(text.splitlines(keepends=True)):
        s = line.lstrip(" ")
        if fence:
            if s.rstrip().startswith(fence) and not s.rstrip().strip(fence[0]):
                fence = None
            continue
        m = re.match(r"(`{3,}|~{3,})", s)
        if m:
            fence = m.group(1)
        elif line.startswith("## "):
            heads.append((i, line))
    return heads
