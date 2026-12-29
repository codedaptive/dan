from dan.model.handoff_path import OLD_HANDOFF_PATH
from dan.ports.session import Session
from dan.runtime.init.carry_handoffs import carry_handoffs
from dan.runtime.output import Output
from dan.timefmt.stamp import Stamp, stamp


def carry_team_handoffs(session: Session, t, lanes, handoff_readable) -> None:
    carry_handoffs(
        session.ports.files,
        lambda: session.ports.open_team(t.manifest).memory,
        {n: t.session_dir(n) / OLD_HANDOFF_PATH for n in [*t.seats(), *lanes]},
        stamp(session.ports.clock.now(), Stamp.UTC),
        lambda line: Output.say_line(session, line),
        lambda line: Output.warn(session, line),
        lambda seat: handoff_readable(t.manifest, seat),
    )
