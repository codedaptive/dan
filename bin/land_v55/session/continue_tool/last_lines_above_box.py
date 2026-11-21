host: object  # set by bin/codeteam-continue before this file runs: its globals, read at call time

__all__ = ('TAIL', 'last_lines_above_box')

TAIL = 6            # non-empty lines above the input box that count as "the last thing it printed"


def last_lines_above_box(text):
    """The non-empty plain lines above the session's input box (the line starting with ❯ between rules)."""
    plains = [host.screen_mod.plain(x) for x in text.splitlines()]
    box = None
    for i in range(len(plains) - 1, -1, -1):
        if plains[i].lstrip().startswith(host.screen_mod.PROMPT):
            box = i
            break
    above = plains[:box] if box is not None else plains
    lines = [l.strip() for l in above if l.strip() and not set(l.strip()) <= set("─━—-▔▁ ")]
    return lines[-host.TAIL:]
