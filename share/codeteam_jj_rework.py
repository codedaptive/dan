"""rework: fold a zone's commits made since its squash into that squash, for codeteam_jj.rework."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def rework(repo, zone_folder, origin, zone, *, config, run=None, lock=None, message=None) -> host.Squash:
    """Fold the zone's commits made since its squash into that squash: same change ID, new commit ID (SPEC v5.5 §7.4, settled S-2); refuses, before any write, a squash gone, in origin or behind it (origin moved and the zone has not been moved onto it), and raises Divergent for a squash whose change has more than one visible commit; raises FoldersOpen while another folder's working copy sits on the squash or its descendants; given a message, also sets it as the squash's description (with nothing to fold, without a fold, but with the same bookmark and @ steps), and raises ValueError for an empty or blank one.

    Under history "ccwuji", under zit_lock(repo, zone, lock=lock), `ccwuji squash <z> --message=<text>` in repo (z is
    zone without its "zone/") remakes the squash at refs/wuji/squash/<z> from the zone's tip (same change ID, new commit
    when the zone or text changed); text is message, or with message None the caller's text of the current squash's
    message (its paragraphs before ccwuji's request lines and trailers); zone_folder and origin are used only when it
    refuses with a conflict only on receipt files, which is settled on the zone as origin holds them and the squash
    made again (codeteam_jj_ccwuji_squash_settled); a zone with no squash out raises JjError, ccwuji's answer that the
    zone has nothing to squash raises JjError with that answer on its `answer`, and ccwuji's refusal (with a failed
    settle step named after it) raises JjError. FoldersOpen and Divergent are not raised.

    On both paths the returned squash is written to the zone's commit record, under the lock; the S-2 record is never
    rewritten, because the loop reads its mtime as the time the squash was last touched. A jj fold first appends the
    change and commit IDs of the commits it folds to the zone's carried list (codeteam_jj_record_carried)."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    # `jj describe -m ""` sets an empty description, which would wipe the squash's message, and a squash under ccwuji
    # keeps the caller's text too, so an empty or blank message is refused on both paths.
    if message is not None and not message.strip():
        raise ValueError("a rework message must not be empty")
    if host.history() == "ccwuji":
        return _ccwuji_rework(repo, zone_folder, origin, zone, message, config, run, lock)
    host._jj_dir(repo)
    host.require_version(zone_folder, config=config, run=run)
    with host.zit_lock(repo, zone, lock=lock):
        squash_id = host._recorded(host._zone_file(repo, host.SQUASH_PREFIX, zone))
        if not squash_id:
            raise host.JjError(f"zone {zone} has no squash to rework")
        folds = host._divergent._rework_folds(zone_folder, squash_id, origin, zone, message, config, run)
        # Both paths meet here before any write. Each rewrites the squash itself (the fold by squashing into it, the
        # message alone by describing it), so every descendant of it moves (a folder cut from the squash is a child of
        # it, not of the work above).
        host._refuse_open_folders(zone_folder, f"{squash_id}::", zone, config, run)
        if folds:
            # Listed before the fold, so the zone's commits it carries into the squash are never unlisted.
            host._record_carried(repo, zone_folder, zone, host._log(
                zone_folder, f"{squash_id}..{zone}", 'change_id ++ " " ++ commit_id ++ "\\n"', config, run), config, run)
            # The squash keeps its change ID, so the S-2 record stays right, and an unsaved edit in the folder is
            # kept (jj-land-publish-hand1.log:148-152, :177-180). With -u the squash keeps its own description
            # (jj 0.47.1).
            host._jj(["squash", "--from", f"{squash_id}..{zone}", "--into", squash_id, "-u"], zone_folder, config, run)
        # On both paths the zone bookmark and the folder's @ end on the squash. The bookmark set only moves forward:
        # with nothing to fold the zone is already in ::squash.
        host._jj(["bookmark", "set", zone, "-r", squash_id], zone_folder, config, run)
        if host._log(zone_folder, "@-", 'change_id ++ "\\n"', config, run).strip() != squash_id:
            host._jj(["new", squash_id], zone_folder, config, run)
        if message is not None:
            # Described last, so a failed squash leaves the description as it was. On jj 0.47.1 describe rewrites
            # the squash (same change ID, new commit ID) and carries the zone bookmark on it and the @ child above it
            # onto the rewritten squash; the same text again prints "Nothing changed." and exits 0. One argv
            # element, never a shell: jj 0.47.1 refuses `-m "-x..."` as an unexpected argument (exit 2) but takes
            # `--message=-x...` as the value.
            host._jj(["describe", squash_id, f"--message={message}"], zone_folder, config, run)
        made = host._read_squash(zone_folder, squash_id, config, run)
        host._record_commit(repo, zone, made.change_id, made.commit_id)
        return made


def _ccwuji_rework(repo, zone_folder, origin, zone, message, config, run, lock):
    # ccwuji names a zone without the "zone/" its branch carries.
    name = zone.removeprefix("zone/")
    with host.zit_lock(repo, zone, lock=lock):
        # A missing ref lists nothing.
        current = host._git(["for-each-ref", "--format=%(contents)", f"refs/wuji/squash/{name}"],
                            repo, config, run).stdout
        if not current.strip():
            raise host.JjError(f"zone {zone} has no squash to rework")
        text = _caller_text(current) if message is None else message
        # One argv item, as on the jj path, so a text starting with "-" is never read as a flag.
        answer = host._ccwuji_squash_settled(repo, zone_folder, origin, ["squash", name, f"--message={text}"], config,
                                             run)
        if answer["outcome"] == "nothing-to-squash":
            # ccwuji answers ok with no change_id here; the answer rides on the error so a caller can tell this from a
            # refusal.
            error = host.JjError(f"zone {zone} has nothing to squash since its origin")
            error.answer = answer
            raise error
        host._record_commit(repo, zone, answer["change_id"], answer["commit"])
    # A conflicted ccwuji squash is refused and moves no ref (one only on receipt files is settled first), so a zone
    # branch never holds a conflict and neither does its squash.
    return host.Squash(answer["change_id"], answer["commit"], False)


def _caller_text(squash_message):
    # ccwuji's squash message is the caller's text, then a paragraph of "- <request>: <subject>" lines, then the trailer
    # paragraph (`ccwuji help squash`).
    paragraphs = squash_message.strip().split("\n\n")[:-1]
    if paragraphs and all(line.startswith("- ") and ": " in line for line in paragraphs[-1].splitlines()):
        paragraphs.pop()
    return "\n\n".join(paragraphs)
