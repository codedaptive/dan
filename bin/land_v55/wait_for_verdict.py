from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def wait_for_verdict(team: Team, change: str | None, rec: dict, folder: Path, cfg: Path, step: str) -> None:
    """The landed record's last G6 step (SPEC v5.5 §8 step 5): a comment-only squash (comment_only_squash) is
    labelled no_build, saved in LANDING_FILE and published at once without G7 (publish_landing, or publish_batch for a
    batch, under `step`); otherwise the [land.docs] after step is first run in the integration folder, its output left
    in that folder's working copy for G7 with integration unmoved (rebuild_landed_docs; land-verdict restores it, all of @ if the
    changed files could not be read, before it moves integration, drop_docs_rebuild), then the G7 commands are printed and kept under "g7"
    (g7_commands; _keep_g7) and the record waits in LANDING_FILE for land-verdict. In a batch each comment-only member is
    labelled no_build and adds nothing to G7's union: G7 runs over rec["changed"] less the files only comment-only members changed; a batch is published at
    once only when every member is comment-only. A waiting batch prints one line naming its members. A publish here
    reports a jj or library failure as `<step> <change>: <error>` (`<step>: <error>` for a batch), exit 1 (jj_failures).
    A single landing sent back or withdrawn after it landed (unapproved_members) is refused, exit 3; a batch member so
    found leaves with its set partners and the rest land again and publish (publish_batch), exit 3
    only when nothing is left to publish."""
    waiting = team.dir / host.LANDING_FILE
    what = step if change is None else f"{step} {change}"
    label = host.no_build_label("comment-only")
    if "batch" not in rec:
        if host.comment_only_squash(team, rec["commit"]):
            rec["no_build"] = label
            host.save_record(waiting, rec)
            print(label)
            with host.jj_failures(what):
                host.publish_landing(team, change, rec, folder, cfg, step)
        else:
            host.rebuild_landed_docs(team, rec, folder, cfg)
            _keep_g7(rec, host.g7_commands(team, folder, rec["base"], rec["changed"]))
            host.save_record(waiting, rec)
        return
    members = host.landing_members(rec)
    built = []
    for member in members:
        if host.comment_only_squash(team, member["commit"]):
            member["no_build"] = label
        else:
            built.append(member)
    if not built:
        rec["no_build"] = label
        host.save_record(waiting, rec)
        print(label)
        with host.jj_failures(what):
            host.publish_batch(team, rec, folder, cfg, step)
        return
    tested = {path for member in built for path in member["changed"]}
    host.rebuild_landed_docs(team, rec, folder, cfg)
    comment_only = {path for member in members if "no_build" in member for path in member["changed"]} - tested
    _keep_g7(rec, host.g7_commands(team, folder, rec["base"],
                                   [path for path in rec["changed"] if path not in comment_only]))
    host.save_record(waiting, rec)
    print(f"batch: {len(members)} squashes wait for one verdict: {' '.join(m['change_id'] for m in members)}")


def _keep_g7(rec: dict, steps: list[dict]) -> None:
    """Keep G7's steps in rec under "g7" and, when G7 ran ccjin, the reached zones with no integration check under
    "g7_no_checks" (g7_commands' no_checks, [] when every zone has one): its presence tells land-verdict to commit
    G7's receipts."""
    rec["g7"] = steps
    if (no_checks := getattr(steps, "no_checks", None)) is not None:
        rec["g7_no_checks"] = no_checks
