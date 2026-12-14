"""rework: remake a zone's squash from the zone's tip with ccwuji, for codeteam_jj.rework."""

import re

from dan.model.history import Refusal

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def rework(repo, zone_folder, origin, zone, *, run=None, lock=None, message=None, wait=True) -> host.Squash:
    """Remake the zone's squash from the zone's tip (SPEC v5.5 §7.4, settled S-2); raises ValueError for an empty or
    blank message.

    Under zit_lock(repo, zone, lock=lock), `ccwuji squash <z> [--message=<text>]` in repo (z is zone without its
    "zone/") remakes the squash at refs/wuji/squash/<z> from the zone's tip (same change ID, new commit when the zone
    or text changed); text is message, or with message None the caller's text of the current squash's message (without
    a last paragraph made wholly of Wuji-<Key> trailers, and the request lines before it). With message None and a
    caller's text that is empty or only ccwuji's default subject "<z>: <n> requests", no --message is passed, so ccwuji
    writes its own subject and request lines from the tip. zone_folder and origin are used only when it refuses with a
    conflict only on receipt files, which is settled on the zone as origin holds them and the squash made again
    (codeteam_jj_ccwuji_squash_settled), as is a zone paused only on receipt files, through `ccwuji resolve`; a zone
    with no squash out raises JjError, ccwuji's answer that the zone has nothing to squash raises JjError with that
    answer on its `answer`, and ccwuji's refusal (with a failed settle step named after it) raises JjError. wait is
    passed to every ccwuji call but `ccwuji resolve` (codeteam_ccwuji: whether a refusal on a held Wuji lock is waited
    out).

    The returned squash is written to the zone's commit record, under the lock; the S-2 record is never rewritten,
    because the loop reads its mtime as the time the squash was last touched."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    # The squash keeps the caller's text, so an empty or blank message is refused.
    if message is not None and not message.strip():
        raise ValueError("a rework message must not be empty")
    # ccwuji names a zone without the "zone/" its branch carries.
    name = zone.removeprefix("zone/")
    with host.zit_lock(repo, zone, lock=lock):
        # A missing ref lists nothing.
        current = host._git(["for-each-ref", "--format=%(contents)", f"refs/wuji/squash/{name}"],
                            repo, run=run).stdout
        if not current.strip():
            raise host.JjError(f"zone {zone} has no squash to rework")
        text = _caller_text(current) if message is None else message
        argv = ["squash", name]
        # A default subject "<z>: <n> requests" is refused by ccwuji once n no longer matches the request lines, and an
        # empty --message is a usage error; so for either, --message is left out and ccwuji writes the subject itself.
        if message is not None or (text and not re.fullmatch(rf"{re.escape(name)}: \d+ requests", text)):
            # One argv item, so a text starting with "-" is never read as a flag.
            argv.append(f"--message={text}")
        answer = host._ccwuji_squash_settled(repo, zone_folder, origin, argv, run=run, wait=wait)
        if answer["outcome"] == Refusal.NOTHING_TO_SQUASH:
            # ccwuji answers ok with no change_id here; the answer rides on the error so a caller can tell this from a
            # refusal.
            error = host.JjError(f"zone {zone} has nothing to squash since its origin")
            error.answer = answer
            raise error
        host._record_commit(repo, zone, answer["change_id"], answer["commit"])
    # A conflicted ccwuji squash is refused and moves no ref (one only on receipt files is settled first), so a zone
    # branch never holds a conflict and neither does its squash.
    return host.Squash(answer["change_id"], answer["commit"], False)


_WUJI_TRAILER = re.compile(r"Wuji-[\w-]+: ")


def _caller_text(squash_message):
    # ccwuji's squash message is the caller's text (or, with none, ccwuji's default subject "<zone>: <n> requests"),
    # then a paragraph of "- <request>: <subject>" lines, then a paragraph of Wuji-<Key> trailers (`ccwuji help
    # squash`). Only a last paragraph made wholly of those trailers is ccwuji's, so a caller's own last paragraph (a
    # Doc-Level line, or the whole text when there is one paragraph) is kept. A message of trailers alone gives an
    # empty text; a default subject comes back as it is, and rework leaves it out.
    paragraphs = squash_message.strip().split("\n\n")
    if all(_WUJI_TRAILER.match(line) for line in paragraphs[-1].splitlines()):
        paragraphs.pop()
        if paragraphs and all(line.startswith("- ") and ": " in line for line in paragraphs[-1].splitlines()):
            paragraphs.pop()
    return "\n\n".join(paragraphs)
