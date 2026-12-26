"""Test records for worktrees, squash approvals, helper transcripts and review requests."""
def work_tree(ports, tree, when, commits=1):
    """Create a base and the requested number of commits, preserving the observation time."""
    ports.files.ensure_folder(tree)
    repo = str(tree)
    ports.git.init(repo)
    wall = ports.clock.now_ns()
    try:
        ports.clock.wall_ns = round(when * 1_000_000_000)
        base = ports.git.commit(repo, "base", allow_empty=True)
        for i in range(commits):
            ports.git.commit(repo, f"work {i}", allow_empty=True)
        return base
    finally:
        ports.clock.wall_ns = wall


def squash_held_test_record(files, records, zone, cid, stamp):
    from urllib.parse import quote

    path = records / f"codeteam-squash-{quote('zone/' + zone, safe='')}"
    files.clock.wall_ns = round(stamp * 1_000_000_000)
    files.write_text(path, cid + "\n")

    return path


def squash_held_test_land_file(files, land, name, content):
    path = land / name
    files.ensure_folder(path.parent)
    files.write_text(path, content)


def squash_held_test_no_send_back_line(zone, cid, stamp):
    import datetime as dt

    rendered = dt.datetime.fromtimestamp(stamp).astimezone().isoformat(timespec="seconds")
    return (f"{zone}: SQUASH HELD {cid}, out and not approved, untouched since {rendered}: "
            "waits on Kong's review (no approval or send-back recorded). Find out why; "
            "codeteam does not ask again.")


def quiet_judge_transcript(files, tmp_path):
    import json
    folder = tmp_path / "session" / "subagents"
    files.ensure_folder(folder)

    def write(tree, state, resumed=False, *, brief=False):
        stamp = "1970-01-12T11:46:40+00:00"
        prompt = {"type": "user", "timestamp": stamp,
                  "message": {"content": f"Read your brief at {tmp_path / 'briefs' / 'repair.md'}" if brief
                              else f"Work in {tmp_path / 'old' if resumed else tree}"}}
        tail = {
            "retry wait": {"type": "api-request", "timestamp": stamp},
            "quiet": prompt,
            "dead": {"type": "user", "timestamp": stamp,
                     "message": {"content": "[Request interrupted by user]"}},
            "blocked": {"type": "assistant", "timestamp": stamp, "message": {"content": [
                {"type": "tool_use", "id": "tool1", "name": "Bash", "input": {"command": "build"}}]}},
            "handed back": {"type": "assistant", "timestamp": stamp,
                            "message": {"content": [{"type": "text", "text": "done"}]}},
        }[state]
        rows = [prompt]
        if resumed:
            rows.append({"type": "attachment", "timestamp": stamp, "attachment": {"type": "queued_command",
                         "prompt": f'<agent-message from="sender">\nWork now in {tree}'}})
        rows.append(tail)
        files.write_text((folder / "agent-lead42.jsonl"), "".join(json.dumps(row) + "\n" for row in rows))
        files.write_text((folder / "agent-lead42.meta.json"), json.dumps({"description": "repair"}))
        return {"transcript": str(tmp_path / "session.jsonl"), "state_since": 998200}

    return write


def write_review(files, land, wo, reviewers, requested, stage=3, state="pending"):
    import json

    row = {"wo": wo, "zone": "eventlog", "reviewers": reviewers, "requested": requested,
           "state": state}
    if stage is not None:
        row["stage"] = stage
    files.ensure_folder(land / "reviews")
    files.write_text(land / "reviews" / f"{wo}.json", json.dumps(row))
