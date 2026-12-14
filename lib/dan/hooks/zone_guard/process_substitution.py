import re

from dan.hooks.zone_guard.strip_keywords import strip_keywords


def process_substitution(seg):
    """The inner commands of the process substitutions in the segment `seg`: for each `<(` or `>(` token, the words
    after it up to the next such token or the segment's end, each with its leading keywords stripped, except
    noglob, which strip_prefix reads as a wrapper (strip_keywords); empty ones are left out. segments() ends a segment
    at a `)`, so the segment's end is where the inner command ends; a nested substitution starts at its own token,
    which ends the one before."""
    opens = [j for j, t in enumerate(seg) if re.fullmatch(r"[<>]\(", t)]
    inner = [strip_keywords(seg[j + 1:k]) for j, k in zip(opens, opens[1:] + [len(seg)])]
    return [words for words in inner if words]
