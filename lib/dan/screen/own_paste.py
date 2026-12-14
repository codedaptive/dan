"""own_paste: is the unsent text in a session's input box the loop's own last delivery, left unsent?

Claude Code shows a long paste collapsed, in whole or in part, as "[Pasted text #N +M lines]" (M the newlines in
that chunk; "[Pasted text #N]" with no count). A paste left unsent shows its head collapsed into placeholders and its
tail as plain text, and draft() joins the box's wrapped lines with spaces, so a wrap can split a word: the text is
compared with all whitespace dropped. The loop sends Enter to what this answers True for, so it answers True only
for what can be checked against sent: a person's paste, or a fragment of the delivery they type again, must not be
submitted."""
import re

_PLACEHOLDER = re.compile(r"\[Pasted text #\d+(?: \+(\d+) lines)?\]")
# A person's short reply ("ok", "yes"), or a short ending typed after their own paste, is the tail of many messages:
# only a remainder this long is taken for the loop's own text, beside a placeholder or not.
_MIN_PLAIN = 20


def own_paste(draft: str, sent: str | None) -> bool:
    """True when draft (screen.draft's text) is what the loop typed as sent, left unsent. With whitespace dropped
    from both, and n the newlines in sent:
    - placeholders only: every placeholder carries a line count and the counts add up to exactly n (a placeholder
      with no count cannot be checked, so a box of only such placeholders is never the loop's own);
    - placeholders and text: the text is the tail of sent, at least _MIN_PLAIN characters, and the counts add up to
      no more than n (a person's paste with a short typed ending such as "." must not match);
    - no placeholder: the text is the tail of sent and at least _MIN_PLAIN characters.
    False for an empty draft or an empty or None sent."""
    if not draft or not sent:
        return False
    counts = _PLACEHOLDER.findall(draft)
    rest = "".join(_PLACEHOLDER.sub("", draft).split())
    lines = sent.count("\n")
    if counts and not rest:
        return all(counts) and sum(int(c) for c in counts) == lines
    if sum(int(c or 0) for c in counts) > lines:
        return False
    return "".join(sent.split()).endswith(rest) and len(rest) >= _MIN_PLAIN
