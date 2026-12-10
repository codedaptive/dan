from __future__ import annotations

# The keys an approval with Kong's fix carries (SPEC v5.5 §7 step 3, §11 "Kong's fold"): the commit he reviewed, the
# text of `git diff` from his fix folder's start commit to its tip, the fix request's name and that tip.
_KEYS = ("reviewed", "fix", "fix_request", "fix_tip")


def fix_record(source: dict) -> dict:
    """The fix part of an approval record, from source: each of reviewed, fix, fix_request and fix_tip that source
    holds with a value other than None. approve --with-fix builds it from what it resolved; save_approval takes it
    from the record a re-record replaces. A source with none of the four keys gives {}."""
    return {key: source[key] for key in _KEYS if source.get(key) is not None}
