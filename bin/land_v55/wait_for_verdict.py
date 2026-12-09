from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wait_for_verdict(team: Team, change: str | None, rec: dict, folder: Path, cfg: Path, step: str) -> None:
    """First, under history "ccwuji", the docs stamp is committed onto integration (stamp_in_landing, SPEC v5.5
    §8 step 4), before a comment-only squash is published or G7 judges the tip, so G7 tests it with the landing; a
    failed stamp is logged and the landing goes on. The landed record's last G6 step (SPEC v5.5 §8 step 5): a
    comment-only squash (comment_only_squash) is labelled no_build, saved in LANDING_FILE and published at once without
    G7 (publish_landing, or publish_batch for a batch, under `step`; under history "ccwuji" only when the whole diff
    from rec["base"] to integration's tip is comment-only too, and then comments_only); otherwise the [land.docs]
    after step is first run, on another history only, in the integration folder, its output left in that folder's
    working copy for G7 with integration unmoved (rebuild_landed_docs; land-verdict restores it, all of @ if the
    changed files could not be read, before it moves integration, drop_docs_rebuild), then, on every history, the G7
    commands are printed and kept under "g7" (g7_steps) and the record waits in LANDING_FILE for land-verdict. In a
    batch with a member that is not comment-only, each comment-only member is labelled no_build before g7_steps, which
    leaves the files only such members changed out of G7; a batch is published at once only when every member is
    comment-only. A waiting batch prints one line naming its members. A publish here reports a jj or library failure
    as `<step> <change>: <error>` (`<step>: <error>` for a batch), exit 1 (jj_failures). A single landing sent back,
    withdrawn or reworked after it landed (unapproved_members) is refused, exit 3; a batch member so found leaves with its set
    partners and the rest land again (reland_rest) and publish (publish_batch; under history "ccwuji" they wait for a
    full G7 instead), exit 3 only when nothing is left to publish."""
    host.stamp_in_landing(team, rec, folder, cfg)
    waiting = team.dir / host.LANDING_FILE
    label = host.no_build_label("comment-only")
    members = host.landing_members(rec)
    cheap = [member for member in members if host.comment_only_squash(team, member["commit"])]
    # The history is read only when every member is comment-only, so a code landing's path reads no manifest.
    ccwuji = len(cheap) == len(members) and host.codeteam_jj.history() == "ccwuji"
    if len(cheap) == len(members) and _whole_diff_comment_only(team, rec, ccwuji):
        for member in members:
            member["no_build"] = label
        rec["no_build"] = label
        host.save_record(waiting, rec)
        print(label)
        kwargs = {"comments_only": True} if ccwuji else {}
        with host.jj_failures(step if change is None else f"{step} {change}"):
            if "batch" in rec:
                host.publish_batch(team, rec, folder, cfg, step, **kwargs)
            else:
                host.publish_landing(team, change, rec, folder, cfg, step, **kwargs)
        return
    if len(cheap) < len(members):
        for member in cheap:
            member["no_build"] = label
    host.rebuild_landed_docs(team, rec, folder, cfg)
    host.g7_steps(team, folder, rec)
    host.save_record(waiting, rec)
    if "batch" in rec:
        print(f"batch: {len(members)} squashes wait for one verdict: {' '.join(m['change_id'] for m in members)}")


def _whole_diff_comment_only(team: Team, rec: dict, ccwuji: bool) -> bool:
    # Under ccwuji the comments-only evidence is for the commit `ccwuji publish` pushes, integration's tip, so §8 step
    # 5's check runs on the whole diff from the base to it (SPEC v5.5, The evidence it records).
    if not ccwuji:
        return True
    return host.comment_only_squash(team, host.out(team.repo, "rev-parse", f"refs/heads/{team.integration}"),
                                    rec["base"])
