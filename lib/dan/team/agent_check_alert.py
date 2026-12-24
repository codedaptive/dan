"""The agent check's one report about a start: a NOTE to the orchestrator (none about the orchestrator itself) and
one notice to Bob."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.errors import HerdrError
from dan.paths.new_stored_names import NEW_STORED


def agent_check_alert(rt, s, missing: list[str], why: str) -> None:
    if "request-lead" in missing:
        why += ", so it cannot start a request lead"
    text = (f"{s.display} started without agents its role allows: {', '.join(missing)}. {why}; codeteam leaves it "
            "as it is and reports this once.")
    if s.key != "orc":
        rt.store.add("general", NEW_STORED.sender, "NOTE", seat_name(rt.team.data.manifest, "orchestrator"), "orc", text)
    try:
        rt.herdr.notify(f"codeteam: {s.display} is missing agents", text)
    except HerdrError as e:
        rt.log(f"agent check {s.display}: notice: {e}")
