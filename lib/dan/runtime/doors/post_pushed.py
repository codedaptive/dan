from dan.ports.session import Session
from dan.runtime.say import Say
from dan.runtime.sleep import Sleep
from dan.manifest.seat_display import seat_display


def post_pushed(session: Session, t, team, lane, feature, sha, message) -> None:
    coord = seat_display(t.m, lane, team["lanes"])
    Say.post(session, t, t.lane_channel(lane), coord, "PUSHED", t.orc_name(),
             f"{sha} feature {feature}: {message}")
    Say.post(session, t, t.general, coord, "PUSHED", t.orc_name(),
             f"{lane} pushed feature {feature} to {t.target} as {sha}; lanes waiting on it run pull-down")
    Sleep.tell_waiting_lanes(session, t, team, feature, coord)
    if t.guard and t.guard in t.assistants and t.guard_per == "push":
        Say.post(session, t, t.assistant_channel(t.guard), coord, "REQUEST", t.guard,
                 f"review {sha} on {t.exchange}: lane {lane}, feature {feature}: {message}")
