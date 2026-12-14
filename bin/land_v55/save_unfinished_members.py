from __future__ import annotations

host: object


def save_unfinished_members(team: Team, rec: dict, remaining: list[dict], shared: dict) -> None:
    """Save unfinished members for retry without masking the original publication error."""
    if not remaining:
        return
    if len(remaining) == 1:
        retry = {**remaining[0], **shared, "review_commit": remaining[0]["commit"]}
    else:
        retry = {**rec, **shared, "batch": remaining}
        retry.pop("g7_placeless", None)
    landing = team.dir / host.LANDING_FILE
    try:
        host.save_record(landing, retry)
    except Exception as error:
        print(f"Failed to save {', '.join(member['change_id'] for member in remaining)} back to {landing}: "
              f"{' '.join(str(error).splitlines())}", file=host.sys.stderr)
