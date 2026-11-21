# take_changelog_section: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def take_changelog_section(text):
    """(the document without its `## Changelog` section, that section's body or ''). The section is the last
    `## Changelog` heading outside fenced code blocks, up to the next such `## ` heading (moot #3890: VERSIONING.md's
    example heading inside a code block was taken, and the text after it went with it)."""
    heads = section_heads(text)
    found = [i for i, line in heads if line.startswith("## Changelog") and line.endswith("\n")]
    if not found:
        return text, ""
    lines = text.splitlines(keepends=True)
    start = found[-1]
    nxt = next((i for i, _ in heads if i > start), None)
    end = nxt if nxt is not None else len(lines)
    before = "".join(lines[:start]).rstrip("\n") + "\n"
    return before + ("\n" + "".join(lines[end:]) if nxt is not None else ""), "".join(lines[start + 1:end]).strip()
